"""One server-side plan for the entire immutable run, never a page of the review queue."""
from dataclasses import dataclass, field

from django.conf import settings

from crm.models import (ImportModelOffer, ImportReviewRevision, ImportPreparedImageApproval, Organization, Person,
                        OrganizationTenantAssignment, PersonTenantAssignment, OrganizationPerson,
                        OrganizationImageSelection, SharedOrganizationTag, Place, OrganizationPlace, PersonPlace)
from crm.services import contact_writes, managed_profiles, place_public, place_relations, sharing_access
from crm.services.domain_backfill import _hash
from crm.services.images import projection as image_projection, selections
from . import completion_taxonomy, image_preparation, jobs, live_matches, matching, review_basis, review_queue, rules
from .review_choices import SOCIAL_FIELDS, TAG_FIELDS, comparison_value, current_profiles
from .completion_contacts import aggregate, fields_for, projection


@dataclass
class Profile:
    ordinal: int
    candidate: dict
    decisions: dict
    key: int
    ctx: dict
    values: dict
    entity: object = None
    links: list = field(default_factory=list)
    places: list = field(default_factory=list)
    approval: object = None
    contacts: object = None
    private_stamp: str = ""
    place_stamp: str = ""

    @property
    def create(self):
        return self.key < 0

    @property
    def attach(self):
        return not self.create and self.ctx["assignment_id"] is None


def _bind_places(pending):
    """Recheck each selected revision, taking one ordered lock set for shared places."""
    ids = {value["place_id"] for _, value, *_ in pending}
    locked = {p.pk: p for p in Place.objects.select_for_update().filter(pk__in=ids, status="ACTIVE").order_by("pk")}
    seen = set()
    for profile, value, flags, ordinal, raw in pending:
        place = locked.get(value["place_id"])
        if not place or place.revision != value["revision"]:
            raise jobs.DraftError("PLACE_CHANGED")
        key = (profile.ordinal, place.pk)
        if key in seen:
            raise jobs.DraftError("PLACE_DUPLICATE")
        seen.add(key)
        profile.places.append((place, flags, ordinal, raw))


def _profiles(state, run, user_id, rows):
    ctx = dict(user_id=user_id, tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id)
    candidates = rules.effective(run.draft.payload)
    if jobs.digest(candidates) != run.basis_digest:
        raise jobs.DraftError("STALE_REVISION")
    latest = {item.candidate.ordinal: item for item in ImportReviewRevision.objects.filter(
        candidate__task__run=run).select_related("candidate").order_by("candidate_id", "-revision").distinct("candidate_id")}
    approved = {row["ordinal"] for row in rows if row["status"] == "APPROVED"}
    tag_rules = rules.tag_rules(run.draft.payload["rules"])
    current = current_profiles(((candidates[i]["type"], latest[i].decisions) for i in approved
                               if candidates[i]["key"] in tag_rules), tenant_id=ctx["tenant_id"],
                               domain_id=ctx["sharing_domain_id"])
    profiles, seen = {}, set()
    pending_places = []
    for ordinal in sorted(approved):
        candidate = candidates[ordinal]
        kind = candidate["type"]
        if kind not in ("actor", "person"):
            continue
        decisions = latest[ordinal].decisions
        actor = kind == "actor"
        model, assignment, name = ((Organization, OrganizationTenantAssignment, "organization") if actor
                                   else (Person, PersonTenantAssignment, "person"))
        key = decisions["identity"].get("target_id", -ordinal - 1)
        if (kind, key) in seen:
            raise jobs.DraftError("DUPLICATE_PROFILE_TARGET")
        seen.add((kind, key))
        entity = None
        assigned = None
        if key > 0:
            entity = model.objects.select_for_update().get(pk=key, sharing_domain_id=state.sharing_domain_id)
            if str(entity.canonical_write_stamp) != decisions["identity"]["stamp"]:
                raise jobs.DraftError("STALE_MATCH_CONTEXT")
            assigned = assignment.objects.select_for_update().filter(
                tenant_id=ctx["tenant_id"], **{name: entity}).values_list("id", flat=True).first()
        profile_ctx = dict(ctx, entity_type=name, entity_id=key, assignment_id=assigned)
        existing = current.get((kind, key), {})
        candidate = rules.review_tags(candidate, tag_rules, existing)
        values = fields_for(candidate, decisions)
        for field in candidate.get("tag_rule_fields", ()):
            if field in values and comparison_value(field, values[field]) == comparison_value(field, existing.get(field)):
                values.pop(field)
        if actor:
            from crm.services.organization_archive import archived_match, unavailable_ids
            if entity and unavailable_ids(ctx["tenant_id"]).filter(organization_id=key).exists():
                raise jobs.DraftError("STALE_REVISION")
            if not entity and archived_match(ctx["tenant_id"], values.get("name"), values.get("org_number")):
                raise jobs.DraftError("ARCHIVED_MATCH")
        if entity:
            if not assigned:
                # A match across offices grants an assignment, never an implicit core edit.
                values = {k: v for k, v in values.items() if k in decisions.get("fields", {}) and k not in TAG_FIELDS}
            else:
                _, access = managed_profiles.tags.lock_context(profile_ctx, sharing_access.Capability.READ_PRIVATE_OVERLAY)
                if access.agreement_id != run.agreement_id:
                    raise jobs.DraftError("ACCESS_DENIED")
            label = "name" if actor else "full_name"
            if label not in decisions.get("fields", {}):
                values.pop(label, None)
        profile = Profile(ordinal, candidate, decisions, key, profile_ctx, values, entity)
        if assigned:
            profile.private_stamp = managed_profiles._token(managed_profiles._snapshot(entity, profile_ctx))
            profile.place_stamp = _hash(place_relations._state(entity, profile_ctx))
        extra = decisions.get("profile_place", {})
        if extra.get("mode") in ("CATALOG", "DEFER"):
            raise jobs.DraftError("PLACE_REQUIRES_CHOICE")
        if extra.get("mode") == "SELECT":
            if extra["owner"] != jobs.digest(decisions["identity"]):
                raise jobs.DraftError("PLACE_IDENTITY_CHANGED")
            flags = {"is_public": extra["is_public"]} if "is_public" in extra else {}
            if flags and not actor:
                raise jobs.DraftError("PLACE_LINK_CONFLICT")
            pending_places.append((profile, extra, flags, ordinal, ""))
        profiles[candidate["key"]] = profile

    for ordinal in sorted(approved):
        candidate = candidates[ordinal]
        refs = review_basis.references(candidate)
        if any(key not in profiles for key in refs):
            raise jobs.DraftError("DEPENDENCY_REQUIRED")
        decisions = latest[ordinal].decisions
        if candidate["type"] == "place" and decisions["place"]["mode"] in ("CATALOG", "DEFER"):
            raise jobs.DraftError("PLACE_REQUIRES_CHOICE")
        if candidate["type"] == "place" and decisions["place"]["mode"] == "OMIT":
            rows[ordinal]["actions"] = []
        if candidate["type"] == "link":
            profiles[refs[1]].links.append((candidate, decisions, ordinal))
        if candidate["type"] == "place" and decisions["place"]["mode"] == "SELECT":
            raw = candidate.get("original_fields", {}).get("original_place_value",
                                                           candidate["fields"].get("original_place_value", ""))
            pending_places.append((profiles[refs[0]], decisions["place"], fields_for(candidate, decisions), ordinal, raw))
    _bind_places(pending_places)
    return profiles, candidates


def _image(state, run, profile, user_id):
    approval = ImportPreparedImageApproval.objects.filter(run=run, ordinal=profile.ordinal).select_related(
        "preparation__asset").order_by("-revision").first()
    if not approval:
        return
    prep = approval.preparation
    _, _, _, digest = image_preparation._scope(
        job_id=state.job_id, user_id=user_id, tenant_id=state.job.tenant_id, revision=state.revision,
        ordinal=profile.ordinal, organization_id=profile.entity.pk if profile.entity else None)
    if digest != prep.scope_digest or prep.reviewer_id != user_id or prep.home_id != state.job.tenant_id:
        raise jobs.DraftError("STALE_IMAGE")
    image_preparation._current_provenance(prep.provenance.get("official_identity"), run, profile.ordinal)
    if prep.asset_id:
        if approval.rights_version != selections.IMAGE_APPROVAL_TEXT_VERSION:
            raise jobs.DraftError("IMAGE_RIGHTS_REQUIRED")
        image_preparation._deny_check(prep.home_id, prep.asset.checksum_sha256)
    profile.approval = approval


def _places(entity, profile):
    actor = profile is not None and profile.ctx["entity_type"] == "organization"
    kind = "organization" if actor else "person"
    domain = entity.sharing_domain_id if entity else profile.ctx["sharing_domain_id"]
    model = OrganizationPlace if actor else PersonPlace
    owner = entity or (Organization if actor else Person)(sharing_domain_id=domain)
    legacy = (owner.municipalities if actor else owner.municipality) or ""
    if profile and profile.places:
        active = list(model.objects.filter(**{kind + "_id": entity.pk}, sharing_domain_id=domain,
                      active=True).values("place_id", "role", "is_primary", "is_public")) if entity else []
        for place, flags, _, _ in profile.places:
            same = next((r for r in active if r["place_id"] == place.pk and r["role"] == "BASE"), None)
            if same:
                if any(same[k] != v for k, v in flags.items()):
                    raise jobs.DraftError("PLACE_LINK_CONFLICT")
            else:
                active.append(dict(place_id=place.pk, role="BASE", is_primary=flags.get("is_primary", False),
                                   is_public=flags.get("is_public", False)))
        if sum(row["is_primary"] for row in active) > 1:
            raise jobs.DraftError("MULTIPLE_PRIMARY_PLACES")
    enabled = settings.STRUCTURED_PLACE_PUBLIC_ENABLED is True
    authoritative = place_public.authoritative(owner)
    if not enabled:
        if authoritative or (profile and any(f.get("is_public") for _, f, _, _ in profile.places)):
            raise jobs.DraftError("PLACE_PUBLIC_UNAVAILABLE")
        return (legacy, []), (legacy, [])
    links = list(place_public.link_query(model).filter(
        **{kind + "_id": entity.pk}, sharing_domain_id=domain)) if entity else []

    def visible(rows):
        places = place_public.project_links(domain, rows)
        text = "; ".join(item["label"] for item in places) if authoritative else legacy
        return text, places

    before = visible(links)
    for place, flags, _, _ in (profile.places if profile else []):
        if flags.get("is_public"):
            links.append(model(place=place, sharing_domain_id=domain, active=True, role="BASE",
                               is_primary=flags.get("is_primary", False), is_public=True))
    # Match the PUBLIC query order. New links follow existing rows of equal priority.
    return before, visible(sorted(links, key=lambda row: not row.is_primary))


def _actor_fields(profile, will_publish, stamp):
    entity = profile.entity
    from crm.serializers_public import PublicActorSerializer
    if not entity:
        return {}
    serializer = PublicActorSerializer()
    shared = list(SharedOrganizationTag.objects.filter(
        organization=entity, tag__sharing_domain_id=entity.sharing_domain_id
    ).order_by("tag__name", "tag_id").values_list("tag__name", flat=True))
    image = None
    if settings.PUBLIC_IMAGE_PROJECTION_ENABLED is True and (entity.is_published or will_publish):
        selection = OrganizationImageSelection.objects.select_for_update().filter(
            organization_id=entity.pk, status="active").first()
        private = not entity.is_published
        if selection:
            stamp.append([selection.pk, selection.revision, list(selection.public_releases.order_by("pk").values_list("pk", flat=True))])
            if private:
                decision = sharing_access.assess_access(**profile.ctx, capability=sharing_access.Capability.READ_IMAGE_HOME)
                if not decision.allowed or selection.tenant_id != profile.ctx["tenant_id"]:
                    raise jobs.DraftError("IMAGE_HOME_ACCESS_DENIED")
        # Project an unpublished selection using the authenticated preview
        # variant. It checks release mappings and deny state without ever
        # making an unpublished actor or image available on PUBLIC.
        projected = image_projection.project_public_image(
            entity, for_editor=private, managed_editor=True, private_tenant_id=profile.ctx["tenant_id"])
        if projected.reason == "safety_unavailable":
            raise jobs.DraftError("IMAGE_SAFETY_UNAVAILABLE")
        current = projected.projection
        image = dict(kind=current.kind, alt=current.alt_text, credit=current.credit, square=current.square.url)
    return dict(editorial_tags=shared, image=image, name=entity.name, description=entity.description, email=serializer.get_email(entity),
                phone=serializer.get_phone(entity), website=entity.website_url, org_number=entity.org_number,
                **{name:getattr(entity,name) for name in SOCIAL_FIELDS})


def _effects(profiles, state, run, user_id, rows):
    actors = {key: p.key for key, p in profiles.items() if p.candidate["type"] == "actor"}
    public, stamps, actor_states, settings_preview = [], {}, {}, []
    for p in profiles.values():
        actions = ["CREATE" if p.create else "ASSIGN" if p.attach else "EXISTING"]
        core = p.values.keys() - {"internal_tags", "tenant_note", "phone_country"}
        if core:
            actions.append("PROFILE")
        label = "name" if p.candidate["type"] == "actor" else "full_name"
        rows[p.ordinal]["label"] = p.values.get(label, getattr(p.entity, label, rows[p.ordinal]["label"]))
        if {"internal_tags", "tenant_note"} & p.values.keys():
            actions.append("PRIVATE")
        if p.places:
            actions.append("PLACE")
        rows[p.ordinal]["actions"] = actions
        stamps[p.ordinal] = [p.private_stamp, p.place_stamp, p.ctx["assignment_id"]]
        delta, current, proposed = completion_taxonomy.prepare(p)
        if delta:
            rows[p.ordinal]["classification"] = delta
            actions.append("CLASSIFICATION")
        if p.candidate["type"] != "actor":
            continue
        _image(state, run, p, user_id)
        old = bool(p.entity and p.entity.is_published)
        new = p.values.get("is_published", old)
        if old != new:
            actions.append("PUBLICATION")
        (prior_text, prior_places), (resulting_text, resulting_places) = _places(p.entity, p)
        before = dict(_actor_fields(p, new, stamps[p.ordinal]), **current, municipality=prior_text, places=prior_places)
        after = {**before, **{k: v for k, v in p.values.items() if k in {
            "name", "description", "email", "website", "org_number", *SOCIAL_FIELDS}}}
        after.update(proposed, municipality=resulting_text, places=resulting_places)
        if "editorial_tags" in p.values:
            shared = p.values["editorial_tags"]
            after["editorial_tags"] = sorted(shared if isinstance(shared, list) else [
                value.strip() for value in shared.split(";") if value.strip()])
        if p.values.get("publish_phone", bool(p.entity and p.entity.publish_phone)):
            after["phone"] = p.values.get("phone", p.entity.phone if p.entity else None)
        else:
            after["phone"] = None
        if p.approval:
            stamps[p.ordinal].append(p.approval.pk)
            if p.approval.preparation.kind != "KEEP":
                actions.append("IMAGE")
                after["image"] = {"kind": p.approval.preparation.kind, "preparation": p.approval.preparation_id,
                                  "organization_id": p.entity.pk if p.entity else None,
                                  "alt": p.approval.alt_text, "credit": p.approval.credit}
        before, after = before if old else None, after if new else None
        actor_states[p.key] = (old, new, p.ordinal, rows[p.ordinal]["label"])
        if before != after:
            public.append(dict(kind="actor", ordinal=p.ordinal, before=before, after=after))

    # Include off-file edges in both directions. Only the actual public resolver
    # is allowed to select the output channels and relationship title.
    people = {p.key: p for p in profiles.values() if p.candidate["type"] == "person"}
    affected = OrganizationPerson.objects.filter(
        sharing_domain_id=state.sharing_domain_id, organization_id__in=actors.values(),
        publish_person=True, status="ACTIVE").select_related("person")
    for link in affected:
        if actor_states[link.organization_id][0] != actor_states[link.organization_id][1]:
            people.setdefault(link.person_id, None)
    for person_id, p in people.items():
        entity = p.entity if p else Person.objects.get(pk=person_id, sharing_domain_id=state.sharing_domain_id)
        old_name = entity.full_name if entity else ""
        new_name = p.values.get("full_name", old_name) if p else old_name
        (prior_text, prior_places), (resulting_text, resulting_places) = _places(entity, p)
        source = (contact_writes._snapshot(entity, p.ctx if p else dict(tenant_id=state.job.tenant_id,
                  sharing_domain_id=state.sharing_domain_id, entity_id=person_id, assignment_id=None))
                  if entity else dict(contacts=[], relations=[], publications=[]))
        original = {str(row["id"]): row for row in source["contacts"]}
        preferred = contact_writes.office_emails(p.ctx, [entity.pk]) if (
            p and entity and not p.attach and any("link_email" in choice for _, choice, _ in p.links)
        ) else {}
        aggregate_data = aggregate(p.candidate if p else {"contacts": []}, p.decisions if p else {},
                                   source, p.links if p else [], actors, preferred_by_edge=preferred)
        patch, updates, before, after, contacts, preferences = aggregate_data
        stamps[f"person-{person_id}"] = _hash(source)
        if p:
            p.contacts = patch, updates, preferences
            if patch["action"] != "KEEP":
                rows[p.ordinal]["actions"].append("CONTACT")
        for actor_id in sorted(before.keys() | after.keys()):
            if actor_id not in actor_states:
                if not p:
                    continue
                actor = Organization.objects.get(pk=actor_id, sharing_domain_id=state.sharing_domain_id)
                actor_states[actor_id] = (actor.is_published, actor.is_published, p.ordinal, actor.name)
            was, will, ordinal, label = actor_states[actor_id]
            old = projection(before.get(actor_id), was, old_name, original, prior_text)
            new = projection(after.get(actor_id), will, new_name, contacts, resulting_text)
            linked = next((n for link, _, n in p.links if actors[review_basis.references(link)[0]] == actor_id),
                          None) if p else None
            if linked is not None:
                rows[linked]["label"] = f"{label} · {new_name}"
                if actor_id in preferences:
                    rows[linked]["actions"].append("PRIVATE")
                edge = after[actor_id]
                if not new and (edge["publish_person"] or edge["public_contact_keys"]):
                    # Hidden settings are shown separately from the PUBLIC projection.
                    # Never include an unrelated profile's private channels here.
                    allowed_ids = {str(c["id"]) for c in source["contacts"] if c["tenant_id"] == state.job.tenant_id}
                    settings_preview.append(dict(
                        actor_name=label, person_name=new_name, title=edge["title"], status=edge["status"],
                        actor_published=will, publish_person=edge["publish_person"], visible=False,
                        selected_contacts=[dict(type=c["type"], value=c["value"]) for key, c in contacts.items()
                                           if key in edge["public_contact_keys"] and (not c["id"] or key in allowed_ids)],
                    ))
            if settings.STRUCTURED_PLACE_PUBLIC_ENABLED is True:
                if old is not None:
                    old["structured_places"] = prior_places
                if new is not None:
                    new["structured_places"] = resulting_places
            if old != new:
                link_ordinal = linked if linked is not None else p.ordinal if p else ordinal
                public.append(dict(kind="person", ordinal=link_ordinal, actor=label, before=old, after=new))
    return public, stamps, settings_preview


def model_trial(job_id):
    from . import model_package, research_package
    return (model_package.staging_job(job_id) or research_package.staging_job(job_id)
            or ImportModelOffer.objects.filter(run__draft__job_id=job_id).exists())


def build(state, run, user_id):
    tenant = state.job.tenant_id
    rows = review_queue.snapshot(run, tenant_id=tenant, domain_id=state.sharing_domain_id)
    counts = dict(approved=0, skipped=0, unresolved=0)
    for row in rows:
        status = row["status"]
        counts[{"APPROVED": "approved", "SKIPPED": "skipped"}.get(status, "unresolved")] += 1
        row["actions"] = ({"link": ["RELATION"], "place": ["PLACE"]}.get(row["kind"], [])
                          if status == "APPROVED" else [])
    plan = dict(contract=1, job_id=state.job_id, revision=state.revision, run_id=run.pk, counts=counts,
                rows=rows, public_changes=[], version=None)
    # ADR-014 excludes transfer to CRM for the entire trial job, including
    # later draft revisions and after expiry or removal of the worker key.
    if model_trial(state.job_id):
        return dict(plan, model_trial=True), {}
    if counts["unresolved"]:
        return plan, {}
    profiles, candidates = _profiles(state, run, user_id, rows)
    public, stamps, plan["contact_settings"] = _effects(profiles, state, run, user_id, rows)
    # A new match appearing after approval also invalidates creation, including
    # an insert on a previously empty target list.
    targets = {r.ordinal: r.data for r in run.tasks.get(kind="MATCH").results.all()}
    projected = [live_matches.effective(c, profiles[c["key"]].decisions) if c["key"] in profiles else c
                 for c in candidates]
    for record in matching._evaluate_basis(projected, tenant_id=tenant, domain_id=state.sharing_domain_id):
        if rows[record["ordinal"]]["status"] == "APPROVED" and record["candidate_kind"] in ("actor", "person"):
            profile = profiles[candidates[record["ordinal"]]["key"]]
            if profile.create and profile.decisions["identity"].get("comparison") != live_matches.comparison(
                    targets[record["ordinal"]], record["data"]):
                raise jobs.DraftError("STALE_MATCH_CONTEXT")
    counts["approved_links"] = sum(row["status"] == "APPROVED" and row["kind"] == "link" for row in rows)
    counts["approved_places"] = sum(len(profile.places) for profile in profiles.values())
    plan["public_changes"] = public
    plan["version"] = jobs.digest([plan, run.basis_digest, run.agreement_id, user_id, sorted(
        (str(k), v) for k, v in stamps.items())])
    return plan, profiles
