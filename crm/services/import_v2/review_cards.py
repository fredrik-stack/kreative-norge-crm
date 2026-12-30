"""Project source-local relationships before paging. No new persistent job or approval state."""
from collections import defaultdict
from uuid import uuid4

from crm.models import ImportPreparedImageApproval
from . import jobs, research_package, review, review_basis, rules


def index(basis):
    by_key = {item["key"]: i for i, item in enumerate(basis)}
    members = defaultdict(list)
    owners = defaultdict(set)
    places = defaultdict(list)
    for i, item in enumerate(basis):
        refs = review_basis.references(item)
        if item["type"] == "link":
            actor, person = (by_key.get(key) for key in refs)
            if actor is not None and person is not None and not any(basis[k].get("excluded") for k in (actor, person, i)):
                members[actor].append((person, i))
                owners[person].add(actor)
        elif item["type"] == "place" and refs[0] in by_key:
            places[by_key[refs[0]]].append(i)
    return members, owners, places


def _nested(members, owners, places, skipped):
    nested = {person for person, ids in owners.items()
              if any(i not in skipped for i in ids) or person in skipped} | {link for links in members.values() for _, link in links}
    nested.update(i for group in places.values() for i in group)
    return nested


def source_summary(payload):
    """Initial main cards, before the reviewer has made any per-card decisions."""
    excluded = set(payload.get("excluded_candidate_keys", []))
    basis = [dict(row, excluded=True) if row["key"] in excluded else row for row in payload["candidates"]]
    members, owners, places = index(basis)
    nested = _nested(members, owners, places, {i for i, row in enumerate(basis) if row.get("excluded")})
    example = next(((actor, people[0][0]) for actor, people in members.items() if people), None)
    return {
        "main_cards": len(basis) - len(nested),
        "link_example": (dict(actor=basis[example[0]]["fields"].get("name"),
                              person=basis[example[1]]["fields"].get("full_name")) if example else None),
    }


def queue(basis, rows):
    members, owners, places = index(basis)
    nested = _nested(members, owners, places, {r["ordinal"] for r in rows if r["status"] == "SKIPPED"})
    cards = []
    for row in rows:
        i = row["ordinal"]
        if i in nested:
            continue
        people = list(dict.fromkeys(person for person, _ in members[i]))
        indices = [i, *people, *(link for _, link in members[i])]
        children = [rows[j] for j in indices + [p for j in indices for p in places[j]]]
        card = dict(row, _search=" ".join(r["label"] for r in children))
        if row["kind"] == "actor":
            card["person_count"] = len(people)
        # All attachments remain traceable, including historical separated skips.
        card["office_filters"] = sorted({f for r in children for f in r.get("office_filters", [])})
        if row["status"] != "SKIPPED":
            open_rows = [r for r in children if r["status"] not in ("APPROVED", "SKIPPED")]
            if open_rows:
                if row["status"] == "APPROVED":
                    card["status"] = "STALE" if any(r["status"] == "STALE" for r in open_rows) else "OPEN"
                card["problem_count"] = sum(r["problem_count"] for r in open_rows)
                if any(r["group"] == "BLOCKED" for r in open_rows):
                    card["group"] = "BLOCKED"
                elif card["problem_count"]:
                    card["group"] = "NEEDS_CHOICE"
        cards.append(card)
    return cards


def _place_offer(place):
    if not place["excluded"] and place["revision"] == 0 and len(place["options"]) == 1:
        return place["options"][0]


def detail(state, run, ordinal, user_id):
    root = review._detail(state, run, ordinal, user_id)
    if root["candidate"]["type"] not in ("actor", "person"):
        return root
    basis = rules.effective(run.draft.payload)
    members, owners, _ = index(basis)
    if basis[ordinal].get("excluded"):
        return root
    people = {}
    related = []
    for person, link in members[ordinal]:
        if person not in people:
            people[person] = review._detail(state, run, person, user_id)
        related.append(dict(person=people[person], link=review._detail(state, run, link, user_id),
                            also_at=[basis[k]["fields"]["name"] for k in sorted(owners[person] - {ordinal})]))
    for profile in [root, *people.values()]:
        for place in profile["related_places"]:
            place["offer"] = _place_offer(place)
    # Bind consent to what was displayed, not to transient provider availability or search permissions.
    shown = [root, *people.values(), *(r["link"] for r in related)]
    facts = [{k: item.get(k) for k in ("review", "matches", "crm_field_stamps", "related_places",
                                       "additional_place", "existing_contacts", "link_preview", "proposed_identity")}
             for item in shown]
    image = ImportPreparedImageApproval.objects.filter(run=run, ordinal=ordinal).order_by("-revision").values_list(
        "revision", flat=True).first() or 0
    card = dict(contacts=related, stamp=jobs.digest([run.pk, facts]), image_revision=image)
    proposal = research_package.offer(run, basis, root, card["stamp"], user_id)
    if proposal:
        card["research"] = proposal
    return dict(root, card=card)


def apply(state, run, ordinal, scope, command, expected_revision, op, request_digest):
    action = command.get("action")
    keys = {"type", "action", "stamp", "image_revision"}
    variants = (keys | {"reason"},) if action == "SKIP" else (keys, keys | {"research"})
    if action not in ("APPROVE", "SKIP") or set(command) not in variants:
        raise review.ReviewError("INVALID_REVIEW_COMMAND")
    root = detail(state, run, ordinal, scope["user_id"])
    card = root.get("card")
    if (not card or root["review"]["revision"] != expected_revision or card["stamp"] != command["stamp"]
            or type(command["image_revision"]) is not int or card["image_revision"] != command["image_revision"]):
        raise review.ReviewError("STALE_REVISION")
    selection = research_package.selected(root, command["research"]) if "research" in command else None
    choice = {"type": action}
    if action == "SKIP":
        choice["reason"] = command["reason"]

    def write(item, decision, revision, *, main=False):
        idx = item["review"]["ordinal"]
        digest = request_digest if main else jobs.digest([str(op), idx, revision, decision])
        return review._write(state, run, idx, scope, decision, revision, op if main else uuid4(), digest,
                             research=selection if main else None)

    def confirm(item, *, main=False):
        current = item["review"]
        if not main and (current["status"] == "SKIPPED" or
                         current["kind"] == "person" and current["status"] == "APPROVED" and action == "APPROVE"):
            return
        rev = current["revision"]
        if action == "APPROVE":
            if current["status"] == "SKIPPED":
                raise review.ReviewError("INVALID_REVIEW_COMMAND")
            for place in item["related_places"]:
                if place.get("offer"):
                    offer = place["offer"]
                    selection = dict(type="PROFILE_PLACE", mode="SELECT", place_id=offer["id"],
                                     place_revision=offer["revision"], place_ordinal=place["ordinal"],
                                     expected_place_revision=place["revision"])
                    rev = write(item, selection, rev).revision
        return write(item, choice, rev, main=main)

    saved = confirm(root, main=True)
    done = set()
    for pair in card["contacts"]:
        person = pair["person"]
        idx = person["review"]["ordinal"]
        if idx not in done and (action == "APPROVE" or not pair["also_at"]):
            confirm(person)
            done.add(idx)
        confirm(pair["link"])
    return saved


def display_counts(state, run, user_id, basis, rows, inputs):
    """Mirror the open card's remaining choices for this page only.

    A place is handled on its owner and a dependency can be resolved by the same
    approval. Neither changes the stored problems or the finalization checks.
    """
    from . import profile_places, review_links
    members, _, _ = index(basis)
    counts = {}
    places = {}
    allowed = None

    def count(i):
        nonlocal allowed
        if i in counts:
            return counts[i]
        candidate, current, deps, edge = inputs[i]
        needed = [item for item in current["problems"] if item["severity"] != "ADVISORY"]
        total = len(needed)
        if candidate["type"] == "link" and current["status"] != "SKIPPED":
            preview = review_links.link_detail(state, candidate, current["decisions"], deps, user_id, edge)
            if preview and not preview["problem"]:
                total -= sum(p["code"] == "DEPENDENCY_REQUIRED" for p in needed)
            elif preview and not any(p["code"] == preview["problem"] for p in needed):
                total += 1
        if candidate["type"] in ("actor", "person"):
            for dep in deps:
                if dep.get("problem") != "PLACE_REQUIRES_CHOICE" or dep["excluded"] or dep["revision"]:
                    continue
                if allowed is None:
                    ctx = dict(user_id=user_id, tenant_id=state.job.tenant_id, sharing_domain_id=state.sharing_domain_id)
                    allowed = profile_places.permitted(ctx, run.agreement_id)
                if allowed and any((p["dependency"] or {}).get("ordinal") == dep["ordinal"]
                                   and p["code"] == "PLACE_REQUIRES_CHOICE" for p in needed):
                    key = tuple(dep["fields"].get(k) for k in (
                        "locality", "original_place_value", "municipality", "region", "country_code"))
                    if key not in places:
                        places[key] = len(profile_places._options(dep["fields"])[1]) == 1
                    total -= places[key]
        counts[i] = total
        return total

    for row in rows:
        i = row["ordinal"]
        row["problem_count"] = count(i) + sum(count(person) + count(link) for person, link in members[i])
