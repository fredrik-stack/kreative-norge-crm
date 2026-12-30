"""Resolve the contact editor's channel choices inside one authorized import link."""
from collections import defaultdict

from django.core.exceptions import ValidationError

from crm.models import OrganizationPersonContactPublication, PersonContact
from crm.services import contact_writes
from crm.services.phone_writes import PhoneWriteValidationError
from . import completion_contacts, jobs, review_choices


def queue_context(state, dependencies, facts):
    """Batch the same office-scoped channels for the authorized queue only.

    decision_facts already restricts profiles to assignments in the active
    office and sharing domain. Never load contacts for a foreign target.
    """
    profiles = facts["profiles"]
    people = {dep["target_id"] for group in dependencies for dep in group
              if dep["key"].startswith("person:") and ("person", dep["target_id"]) in profiles}
    contacts, selected = defaultdict(list), defaultdict(list)
    ctx = dict(tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id)
    if people:
        for row in PersonContact.objects.filter(
            tenant_id=ctx["tenant_id"], person_id__in=people, person__sharing_domain_id=ctx["sharing_domain_id"]
        ).order_by("id").values(*review_choices.CONTACT_FIELDS):
            contacts[row["person_id"]].append(row)
    edges = [pk for pk, _ in facts["links"].values()]
    if edges:
        publications = OrganizationPersonContactPublication.objects.filter(
            organization_person_id__in=edges, contact__tenant_id=ctx["tenant_id"], contact__person_id__in=people,
        ).values_list("organization_person_id", "contact__person_id", "contact_id")
        for edge, person, pk in publications:
            selected[edge, person].append(str(pk))
    preferred = contact_writes.office_emails(ctx, people) if edges else {}
    return dict(profiles=profiles, contacts=contacts, selected=selected, preferred=preferred)


def _basis(dependency, state, user_id, queue):
    from . import review

    candidate, decisions, propose = dependency["_link_context"]
    actor = candidate["type"] == "actor"
    field = "name" if actor else "full_name"
    name = candidate["fields"].get(field, "")
    target = dependency["target_id"]
    problem = dependency["problem"]
    if problem == "DEPENDENCY_REQUIRED" and propose and not decisions.get("identity"):
        problem = None
    profile = {}
    if target and queue is not None:
        profile = queue["profiles"].get((candidate["type"], target), {})
    elif target:
        name, profile = review._visible_profile(candidate["type"], target, state, user_id)
        profile = profile or {}
    values = completion_contacts.fields_for(candidate, decisions)
    if not target or field in decisions.get("fields", {}):
        name = values.get(field, name)
    return name, profile, values, problem


def owner(dependencies):
    return jobs.digest([(row["key"], row["target_id"]) for row in dependencies
                        if row["key"].startswith(("actor:", "person:"))])


def link_detail(state, candidate, decisions, dependencies, user_id, crm=None, *, aliases=None, omitted=None, queue=None):
    """A preview never grants contact access or approves a dependency."""
    if candidate["type"] != "link":
        return None
    deps = {dep["key"].partition(":")[0]: dep for dep in dependencies if "_link_context" in dep}
    if not {"actor", "person"} <= deps.keys():
        return None
    actor, person = deps["actor"], deps["person"]
    actor_id, person_id = actor["target_id"], person["target_id"]
    actor_name, profile, values, problem = _basis(actor, state, user_id, queue)
    published = values.get("is_published", profile.get("is_published", False))
    person_name, allowed, _, person_problem = _basis(person, state, user_id, queue)
    problem = problem or person_problem
    scope = owner(dependencies)
    fields = decisions.get("fields", {})
    if any(item.get("link_owner", scope) != scope for item in fields.values()):
        problem = problem or "CONTACT_CHANNEL_CHANGED"
        decisions = decisions | {"fields": {k: v for k, v in fields.items() if v.get("link_owner", scope) == scope}}
    tenant_id = state.job.tenant_id
    ctx = {"tenant_id": tenant_id, "sharing_domain_id": state.sharing_domain_id}
    source, contacts, _ = person["_link_context"]
    rows = []
    old = {}
    preferred = []
    if queue is not None:
        if person_id and allowed:
            rows = queue["contacts"][person_id]
            if profile and actor_id and crm:
                edge_id, old = crm
                old = dict(old, public_contact_keys=queue["selected"][edge_id, person_id])
                preferred = queue["preferred"].get(edge_id, [])
    elif person_id and allowed:
        rows = list(PersonContact.objects.filter(person_id=person_id, tenant_id=tenant_id).order_by("id")
                    .values(*review_choices.CONTACT_FIELDS))
        if profile and actor_id:
            pair = (actor_id, person_id)
            if crm is None:
                crm = review_choices.current_links([pair], tenant_id=tenant_id, domain_id=ctx["sharing_domain_id"]).get(pair)
            if crm:
                edge_id, old = crm
                selected = OrganizationPersonContactPublication.objects.filter(
                    organization_person_id=edge_id, contact__tenant_id=tenant_id, contact__person_id=person_id,
                ).values_list("contact_id", flat=True)
                old = dict(old, public_contact_keys=[str(pk) for pk in selected])
                preferred = contact_writes.office_emails(ctx, [person_id]).get(edge_id, [])
    # Only parse edits still bound to the authorized person's current contact IDs.
    existing = {row["id"]: review_choices.contact_stamp(row) for row in rows}
    if any(edit["contact_id"] is not None and existing.get(edit["contact_id"]) != edit.get("existing_stamp")
           for edit in contacts.get("contacts", {}).values()):
        problem = "CONTACT_CHANNEL_CHANGED"
        contacts = {}
    try:
        _, sources, parsed = completion_contacts.channels(source, contacts, {"contacts": rows})
    except (contact_writes.ContactWriteError, jobs.DraftError, ValidationError, PhoneWriteValidationError):
        problem = problem or "CONTACT_CHANNEL_UNAVAILABLE"
        sources, parsed = {}, {}
    edge, tokens, channel_problem = completion_contacts.link_channels(
        candidate, decisions, actor_id or 0, person_id, old, sources, parsed)
    if set(edge["public_contact_keys"]) - parsed.keys():
        problem = problem or "CONTACT_CHANNEL_UNAVAILABLE"
    if aliases is not None:
        # Private to this invocation. Resolve conflicts on every reference to
        # the same final channel with one action, without exposing source IDs.
        by_value = {key: token for token, key in tokens.items()}
        for item in candidate["contact_choices"]:
            source_id = item["contact_source_id"]
            if source_id in sources:
                aliases[source_id] = by_value[sources[source_id]]
    preferred_keys, email_stamp, email_problem = completion_contacts.link_emails(
        candidate, decisions, actor_id or 0, person_id, preferred, tokens, parsed)
    problem = problem or channel_problem or email_problem
    if queue is not None:
        return {"problem": problem}
    dismissible = []
    if problem == "CONTACT_CHANNEL_UNAVAILABLE":
        # The file's publication request can outlive an explicitly omitted
        # source. Bind dismissal to that omission, not a mutable list index.
        originals = {row["contact_source_id"]: row for row in source["contacts"]}
        for choice in candidate["contact_choices"]:
            identifier = choice["contact_source_id"]
            edit = person["channel_choices"].get(identifier)
            publish = decisions.get("channels", {}).get(identifier, choice.get("publish_contact"))
            if (publish is True and edit and edit[0] == "OMIT" and identifier in originals
                    and identifier not in sources and identifier not in decisions.get("link_sources", {})):
                key = review_choices.profile_stamp([state.job_id, state.revision, scope, candidate["key"]],
                                                   [originals[identifier], edit])
                dismissible.append(dict(key=key, value=originals[identifier].get("contact_value") or ""))
                if omitted is not None:
                    omitted[key] = identifier
    selected = set(edge["public_contact_keys"])
    channels = []
    for token, key in tokens.items():
        row = parsed[key]
        channels.append(dict(key=token, type=row["type"], value=row["value"], selected=key in selected,
                             primary=row["is_primary"], preferred=token in preferred_keys))
    public = None if problem else completion_contacts.projection(edge, published, person_name, parsed, "")
    return dict(actor_name=actor_name, person_name=person_name, title=edge["title"], status=edge["status"],
                actor_published=published, publish_person=edge["publish_person"], visible=bool(public),
                public_contacts=public["public_contacts"] if public else [], channels=channels, problem=problem,
                preferred_keys=preferred_keys, email_stamp=email_stamp, existing=bool(old),
                omitted_publications=dismissible)


def apply(command, state, candidate, decisions, dependencies, user_id):
    aliases = {}
    omitted = {}
    preview = link_detail(state, candidate, decisions, dependencies, user_id, aliases=aliases, omitted=omitted)
    if not preview:
        raise review_choices.invalid()
    key = command.get("key")
    valid = {row["key"]: row["type"] for row in preview["channels"]}
    if command["type"] == "LINK_DISMISS" and set(command) == {"type", "key"}:
        if not isinstance(key, str) or key not in omitted:
            raise jobs.DraftError("CONTACT_CHANNEL_CHANGED")
        # Ignore this source request. False could unpublish a CRM address
        # if the source were subsequently restored and matched to it.
        decisions.setdefault("channels", {})[omitted[key]] = None
        return
    if command == {"type": "LINK_RESET"} and preview["problem"] == "CONTACT_CHANNEL_CHANGED":
        decisions["link_public"] = {k: v for k, v in decisions.get("link_public", {}).items() if k in valid}
        # Never transfer a positive source override to an address that changed.
        for source_id, token in list(decisions.get("link_sources", {}).items()):
            if aliases.get(source_id) != token:
                decisions["channels"][source_id] = False
                del decisions["link_sources"][source_id]
        scope = owner(dependencies)
        decisions["fields"] = {k: v for k, v in decisions.get("fields", {}).items()
                               if v.get("link_owner", scope) == scope}
        email = decisions.get("link_email")
        if email and (email["stamp"] != preview["email_stamp"] or set(email["keys"]) - valid.keys()):
            decisions.pop("link_email")
        return
    if preview["problem"] not in (None, "CONTACT_CHANNEL_CONFLICT"):
        raise jobs.DraftError(preview["problem"])
    if command["type"] == "LINK_CHANNEL" and set(command) == {"type", "key", "public"}:
        if not isinstance(key, str) or type(command["public"]) is not bool:
            raise review_choices.invalid()
        if key not in valid:
            raise jobs.DraftError("CONTACT_CHANNEL_CHANGED")
        decisions.setdefault("link_public", {})[key] = command["public"]
        for source_id, token in aliases.items():
            if token == key:
                decisions.setdefault("channels", {})[source_id] = command["public"]
                decisions.setdefault("link_sources", {})[source_id] = key
        return
    if command["type"] == "LINK_EMAIL" and set(command) == {"type", "keys", "expected_stamp"}:
        keys = command["keys"]
        if (not isinstance(keys, list) or len(keys) > 100 or not all(isinstance(k, str) for k in keys)
                or len(set(keys)) != len(keys)):
            raise review_choices.invalid()
        if preview["email_stamp"] != command["expected_stamp"] or any(valid.get(k) != "EMAIL" for k in keys):
            raise jobs.DraftError("CONTACT_CHANNEL_CHANGED")
        decisions["link_email"] = {"keys": keys, "stamp": preview["email_stamp"]}
        return
    raise review_choices.invalid()
