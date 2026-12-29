"""Build the same explicit 6B aggregate used by the contact editor and its public preview."""
from crm.services import contact_writes, contact_public
from crm.services.contact_identity import contact_identity

from . import jobs, review_basis, review_choices


def fields_for(candidate, decisions):
    result = {}
    for field in sorted(review_choices.EDITABLE[candidate["type"]]):
        value = review_choices.effective_value(candidate, decisions, field)
        if field in review_choices.TAG_FIELDS and not review_choices.comparison_value(field, value):
            choice = decisions.get("fields", {}).get(field, {})
            if not (choice.get("confirm_clear") is True and choice.get("crm_stamp")):
                continue
        if value is not None and value != "":
            result[field] = value
    return result


def channels(candidate, choices, state):
    rows = {row["id"]: dict(id=row["id"], type=row["type"], value=row["value"], key=str(row["id"]),
                            region=row["normalization_region"], is_primary=row["is_primary"], action="KEEP")
            for row in state["contacts"]}
    # A source column can only reuse the final identity of a channel on this person.
    identities = {}
    deleted = set()
    edits = list(choices.get("contacts", {}).values())
    decided = {item["source_id"] for item in edits}
    source = {}
    for contact in candidate["contacts"]:
        key = contact["contact_source_id"]
        if key not in decided and contact.get("contact_value"):
            edits.append(dict(mode="USE", contact_id=None, source_id=key, kind=contact.get("contact_type"),
                              raw=contact["contact_value"], primary=contact.get("contact_primary") is True,
                              country=contact.get("contact_country") or candidate["fields"].get("phone_country")))
    explicit = {item["kind"] for item in choices.get("contacts", {}).values() if item.get("primary")}
    edits.sort(key=lambda choice: choice["contact_id"] is None)
    primary_types = {row["type"] for row in state["contacts"] if row["is_primary"]}
    for index, item in enumerate(edits):
        identifier, key = item["contact_id"], item["source_id"]
        if item["mode"] == "REMOVE":
            rows[identifier]["action"] = "DELETE"
            old = next(row for row in state["contacts"] if row["id"] == identifier)
            deleted.add((old["type"], old["comparison_key"]))
        if item["mode"] != "USE":
            continue
        region = item.get("country") or None
        kind = item["kind"]
        identity = contact_identity(kind, item["raw"], region=region)
        if identifier is None and not identities:
            for original in state["contacts"]:
                final = rows[original["id"]]
                if final["action"] == "DELETE":
                    continue
                comparison = original["comparison_key"] if final["action"] == "KEEP" else contact_identity(
                    final["type"], final["value"], region=final["region"])["comparison_key"]
                identities[final["type"], comparison] = original["id"]
        comparison = (kind, identity["comparison_key"])
        duplicate = identities.get(comparison)
        if identifier is None and duplicate is None and comparison in deleted:
            raise jobs.DraftError("CONTACT_CONTEXT_CHANGED")
        if identifier is None and duplicate is not None:
            explicit_primary = key in decided and item["primary"]
            source_primary = item["primary"] and kind not in explicit and kind not in primary_types and rows[duplicate]["id"] is None
            if (explicit_primary or source_primary) and not rows[duplicate]["is_primary"]:
                for previous in rows.values():
                    if previous["type"] == kind and previous["is_primary"] and previous["action"] != "DELETE":
                        previous.update(is_primary=False, action="SET")
                rows[duplicate].update(is_primary=True, action="SET")
            if key:
                source[key] = rows[duplicate]["key"]
            continue
        # Source preferences must not silently displace an established primary channel.
        primary = item["primary"] and (key in decided or kind not in explicit and kind not in primary_types)
        if primary:
            for previous in rows.values():
                if previous["type"] == kind and previous["is_primary"] and previous["action"] != "DELETE":
                    previous.update(is_primary=False, action="SET")
        row_key = str(identifier) if identifier is not None else f"import-{index}"
        rows[identifier or row_key] = dict(key=row_key, id=identifier, action="SET", type=kind,
                                           value=item["raw"], region=region, is_primary=primary)
        if identifier is None:
            identities[comparison] = row_key
        if key:
            source[key] = row_key
    patch = {"action": "KEEP"}
    if any(row["action"] != "KEEP" for row in rows.values()):
        patch = {"action": "EDIT", "rows": list(rows.values())}
    parsed = contact_writes._parse_channels(patch, state)
    if parsed is None:
        parsed = [dict(row, key=str(row["id"])) for row in state["contacts"]]
    return patch, source, {row["key"]: row for row in parsed}


def link_channels(link, choice, actor_id, person_id, old, sources, parsed):
    """One visible control per final value, including manual and CRM-only contacts.

    The token binds a proposed contact to this pair and its current publication
    basis. Neither a mutable array position nor a source ID conveys permission.
    """
    selected = set(old.get("public_contact_keys", []))
    context = [link["key"], actor_id if actor_id > 0 else None, person_id,
               old.get("status"), old.get("publish_person")]
    tokens = {
        review_choices.profile_stamp(context, [row["id"], row["type"], row["value"],
                                              row["comparison_key"], key in selected]): key
        for key, row in parsed.items()
    }
    explicit = choice.get("link_public", {})
    changed = {tokens[token]: value for token, value in explicit.items() if token in tokens}
    problem = "CONTACT_CHANNEL_CHANGED" if explicit.keys() - tokens.keys() else None
    values = {}
    for row in link["contact_choices"]:
        source_id = row["contact_source_id"]
        key = sources.get(source_id)
        bound = choice.get("link_sources", {}).get(source_id)
        if bound and (key is None or tokens.get(bound) != key):
            problem = "CONTACT_CHANNEL_CHANGED"
            continue
        if key in changed:
            continue
        publish = choice.get("channels", {}).get(source_id, row.get("publish_contact"))
        if publish is None:
            continue
        if key is None:
            if publish:
                problem = "CONTACT_CHANNEL_UNAVAILABLE"
        elif values.setdefault(key, publish) != publish:
            problem = "CONTACT_CHANNEL_CONFLICT"
    for key, value in (values | changed).items():
        if value:
            selected.add(key)
        else:
            selected.discard(key)
    edge = {"organization_id": actor_id, "title": None, "role": None, "publish_person": False,
            "status": "ACTIVE", **old, **fields_for(link, choice), "public_contact_keys": sorted(selected)}
    # The historical source column is retained for provenance only.
    edge["role"] = old.get("role")
    if old and "status" not in choice.get("fields", {}):
        edge["status"] = old["status"]
    return edge, tokens, problem


def link_emails(link, choice, actor_id, person_id, preferred, tokens, parsed):
    emails = {token: parsed[key] for token, key in tokens.items() if parsed[key]["type"] == "EMAIL"}
    by_id = {row["id"]: token for token, row in emails.items() if row["id"] is not None}
    original = [by_id[pk] for pk in preferred if pk in by_id]
    stamp = review_choices.profile_stamp([link["key"], actor_id if actor_id > 0 else None, person_id], original)
    changed = choice.get("link_email")
    if changed is None:
        return original, stamp, None
    if changed["stamp"] != stamp or set(changed["keys"]) - emails.keys():
        return original, stamp, "CONTACT_CHANNEL_CHANGED"
    return changed["keys"], stamp, None


def aggregate(candidate, decisions, state, links, actors, *, preferred_by_edge):
    patch, sources, parsed = channels(candidate, decisions, state)
    existing = {row["organization_id"]: row for row in state["relations"]}
    before = {}
    for actor_id, edge in existing.items():
        selected = [str(cid) for _, link_id, cid in state["publications"] if link_id == edge["id"]]
        before[actor_id] = dict(organization_id=actor_id, role=edge["role"], title=edge["title"],
                                status=edge["status"], publish_person=edge["publish_person"],
                                public_contact_keys=sorted(selected))
    after = dict(before)
    updates, preferences = [], {}
    for link, choice, ordinal in links:
        actor_id = actors[review_basis.references(link)[0]]
        old = before.get(actor_id, {})
        person_id = decisions.get("identity", {}).get("target_id")
        edge, tokens, problem = link_channels(link, choice, actor_id, person_id, old, sources, parsed)
        if problem:
            raise jobs.DraftError(problem)
        if "link_email" in choice:
            old_emails = preferred_by_edge.get(existing.get(actor_id, {}).get("id"), [])
            preferred, _, problem = link_emails(link, choice, actor_id, person_id, old_emails, tokens, parsed)
            if problem:
                raise jobs.DraftError(problem)
            chosen = [parsed[tokens[token]] for token in preferred]
            if [row["id"] for row in chosen] != old_emails:
                preferences[actor_id] = [row["comparison_key"] for row in chosen]
        if actor_id in after and after[actor_id] != old:
            raise jobs.DraftError("DUPLICATE_LINK")
        after[actor_id] = edge
        if edge != old:
            updates.append(dict(edge, action="SET"))
    if any(key not in parsed for row in after.values() for key in row["public_contact_keys"]):
        raise jobs.DraftError("CONTACT_IN_USE")
    return patch, updates, before, after, parsed, preferences


def projection(edge, published, name, contacts, municipality):
    if edge is None:
        return None
    keys = set(edge["public_contact_keys"])
    if not keys.issubset(contacts):
        raise jobs.DraftError("CONTACT_CHANNEL_UNAVAILABLE")
    # The final check shows the public actor page. For new contacts the
    # insertion order of the parsed patch breaks ties, just as the writer
    # will assign IDs. The edge's string keys do not encode this order.
    selected = sorted(
        (row for key, row in contacts.items() if key in keys),
        key=lambda row: contact_public.html_order_key(row["type"], row["is_primary"], row["id"]),
    )
    projected = contact_public.project_people(actor_published=published, ordered=True, rows=[
        dict(edge, full_name=name, municipality=municipality, selected_contacts=selected)
    ])
    return projected[0] if projected else None
