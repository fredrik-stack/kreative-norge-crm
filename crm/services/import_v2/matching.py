"""Read-only identity suggestions for one immutable Import 2.0 basis."""
from collections import defaultdict
from hashlib import sha256
import json
import re
import unicodedata
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.db.models import Q
from django.db.models.expressions import RawSQL

from crm.models import (
    Organization, OrganizationPerson, OrganizationPlace, OrganizationTenantAssignment,
    Person, PersonContact, PersonPlace, PersonTenantAssignment,
)
from crm.services.contact_identity import contact_identity
from crm.services.phone_writes import PhoneWriteValidationError

MAX_REFERENCES = 10
MATCH_LIMIT = MAX_REFERENCES + 1
SHARED_HOSTS = frozenset({
    "bandcamp.com", "facebook.com", "instagram.com", "linkedin.com", "linktr.ee",
    "soundcloud.com", "spotify.com", "tiktok.com", "wordpress.com", "wixsite.com", "youtube.com",
})


def normalized_name(value):
    return " ".join(unicodedata.normalize("NFKC", value or "").casefold().split())


def name_variants(kind, name):
    """Small exact buckets only. A spelling key never establishes identity."""
    text = normalized_name(name)
    if kind == "actor":
        text = re.sub(r"\s+(?:a[./ ]*s|asa|ans|enk|sa|nuf|da)\.?$", "", text)
    keys = set()
    for spelling in (text, text.replace("æ", "ae").replace("ø", "oe").replace("å", "aa"),
                     text.replace("æ", "a").replace("ø", "o")):
        plain = "".join(c for c in unicodedata.normalize("NFKD", spelling) if not unicodedata.combining(c))
        words = re.findall(r"[^\W_]+", plain)
        compact = "".join(words)
        if len(compact) >= 4:
            keys.add(("compact", compact))
        if (kind == "person" and len(words) >= 2 and min(len(words[0]), len(words[-1])) >= 2
                and words[0].isalpha() and words[-1].isalpha()):
            keys.add(("ends", words[0], words[-1]))
    return keys


def organization_number(value):
    digits = re.sub(r"[ .]", "", value or "")
    if not re.fullmatch(r"[0-9]{9}", digits):
        return None
    check = (-sum(int(digit) * weight for digit, weight in zip(digits, (3, 2, 7, 6, 5, 4, 3, 2)))) % 11
    return digits if check == int(digits[-1]) else None


def website_host(value):
    if not value or len(value) > 2048:
        return None
    try:
        url = urlsplit(value if "://" in value else "https://" + value)
        if url.scheme not in ("https", "http") or url.username or url.password or url.port not in (None, 80, 443):
            return None
        host = (url.hostname or "").rstrip(".").removeprefix("www.").encode("idna").decode("ascii")
    except (UnicodeError, ValueError):
        return None
    if not re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]*", host):
        return None
    if any(host == shared or host.endswith("." + shared) for shared in SHARED_HOSTS):
        return None
    return host


def _place_keys(country, region, municipality, locality):
    # A locality alone is ambiguous. Require a country and another geographic component.
    country = (country or "").upper()
    if not re.fullmatch(r"[A-Z]{2}", country):
        return set()
    region, municipality, locality = map(normalized_name, (region, municipality, locality))
    keys = set()
    if region and municipality:
        keys.add((country, "MUNICIPALITY", region, municipality))
    for name in (municipality, locality):
        if region and name:
            keys.add((country, "AREA", region, name))
    if locality and (municipality or region):
        keys.add((country, "LOCALITY", municipality or region, locality))
    return keys


def _input_signals(candidate):
    fields = candidate["fields"]
    if candidate["type"] == "actor":
        return {name: {value} for name, value in (
            ("NAME", normalized_name(fields.get("name"))),
            ("ORGANIZATION_NUMBER", organization_number(fields.get("org_number"))),
            ("WEBSITE_DOMAIN", website_host(fields.get("website"))),
        ) if value}
    signals = defaultdict(set)
    name = normalized_name(fields.get("full_name"))
    if name:
        signals["NAME"].add(name)
    for contact in candidate["contacts"]:
        if contact.get("conflicts"):
            continue
        kind = contact.get("contact_type")
        try:
            key = contact_identity(kind, contact.get("contact_value"),
                                   region=contact.get("contact_country") or fields.get("phone_country") or None)["comparison_key"]
        except (ValidationError, PhoneWriteValidationError):
            continue
        if key:
            signals[kind].add(key)
    return signals


def _inputs(basis):
    signals = {c["key"]: _input_signals(c) for c in basis if c["type"] in ("actor", "person") and not c.get("excluded")}
    for key, values in signals.items():
        for name in values.get("NAME", ()):
            values["NAME_VARIANT"] = name_variants(key.split(":", 1)[0], name)
    related_actors = defaultdict(set)
    for candidate in basis:
        fields = candidate["fields"]
        if candidate["problems"] or candidate.get("excluded"):
            continue
        if candidate["type"] == "place":
            key = f"{fields.get('entity_type')}:{fields.get('entity_source_id')}"
            if key in signals:
                places = _place_keys(fields.get("country_code"), fields.get("region"), fields.get("municipality"),
                                     fields.get("locality") or fields.get("original_place_value"))
                if places:
                    signals[key].setdefault("PLACE_CONTEXT", set()).update(places)
        elif candidate["type"] == "link":
            related_actors["person:" + fields["person_source_id"]].add("actor:" + fields["actor_source_id"])
    return signals, related_actors


def _crm_profiles(model, name_field, domain_id, input_keys, *, registration=None, tenant_id=None):
    fields = ["pk", name_field, "canonical_write_stamp"]
    actor = model is Organization
    if actor:
        fields += ["org_number", "website_url"]
    signals, profiles = defaultdict(set), {}
    if not input_keys:
        return signals, profiles
    rows = model.objects.filter(sharing_domain_id=domain_id)
    if actor:
        from crm.services.organization_archive import unavailable_ids
        rows = rows.exclude(pk__in=unavailable_ids(tenant_id))
    for pk, name, stamp, *actor_fields in rows.order_by("pk").values_list(*fields).iterator():
        values = {"NAME": normalized_name(name)}
        if actor:
            org_number, website = actor_fields
            values.update(ORGANIZATION_NUMBER=organization_number(org_number), WEBSITE_DOMAIN=website_host(website))
        variants = name_variants("actor" if actor else "person", name) if input_keys.get("NAME_VARIANT") else ()
        for signal, value in [*values.items(), *(("NAME_VARIANT", key) for key in variants)]:
            if value in input_keys.get(signal, ()) and len(signals[signal, value]) < MATCH_LIMIT:
                signals[signal, value].add(pk)
                profiles[pk] = str(stamp)
                if registration is not None and values.get("ORGANIZATION_NUMBER"):
                    registration[pk] = values["ORGANIZATION_NUMBER"]
    return signals, profiles


def _stored_contacts(people, signals, *, tenant_id, domain_id, own_people):
    if not (signals.get("PHONE") or signals.get("EMAIL")):
        return
    # Do not even query contacts owned by another tenant or a different domain.
    contacts = PersonContact.objects.filter(tenant_id=tenant_id, person__sharing_domain_id=domain_id,
                                            person_id__in=own_people, comparison_key__isnull=False)
    for pk, kind, key, normalized, stamp in contacts.order_by("person_id", "pk").values_list(
        "person_id", "type", "comparison_key", "normalized_value", "person__canonical_write_stamp",
    ).iterator():
        if kind == "PHONE" and key != normalized:
            continue
        if key in signals.get(kind, ()) and len(people[0][kind, key]) < MATCH_LIMIT:
            people[0][kind, key].add(pk)
            people[1][pk] = str(stamp)


def _stored_places(model, entity, ids, *, domain_id, own, include_public):
    target = entity + "_id"
    visibility = Q(**{target + "__in": own})
    if include_public:
        visibility |= Q(is_public=True, organization__is_published=True)
    rows = model.objects.filter(visibility, **{target + "__in": ids}, sharing_domain_id=domain_id,
                                active=True, place__status="ACTIVE").values_list(
        target, "place__country_code", "place__region", "place__municipality", "place__locality",
    )
    places = defaultdict(set)
    for pk, *values in rows.iterator():
        places[pk].update(_place_keys(*values))
    return places


def _key_union(inputs, keys):
    merged = defaultdict(set)
    for key in keys:
        for name, values in inputs[key].items():
            merged[name].update(values)
    return merged


def _identity_outcome(kind, hits, overflow, values, key_hit_sets):
    if not hits:
        return "NO_MATCH"
    if overflow:
        return "AMBIGUOUS"
    key_signals = {"ORGANIZATION_NUMBER", "WEBSITE_DOMAIN"} if kind == "actor" else {"EMAIL", "PHONE"}
    key_targets = {pk for pk, evidence in hits.items() if evidence & key_signals}
    if len(key_targets) > 1:
        return "AMBIGUOUS" if set.intersection(*key_hit_sets) else "CONFLICT"
    if len(key_targets) == 1:
        pk = next(iter(key_targets))
        evidence = hits[pk]
        if kind == "actor" and "ORGANIZATION_NUMBER" in evidence:
            return "IDENTITY_CONTEXT"
        if kind == "actor" and "WEBSITE_DOMAIN" in evidence and values.get("ORGANIZATION_NUMBER"):
            # A website does not resolve an unmatched submitted registration number.
            return "CONFLICT"
        if kind == "person" and {"NAME", "EMAIL"} <= evidence and "ACTOR_RELATION" in evidence:
            return "IDENTITY_CONTEXT"
        return "PROBABLE"
    return "AMBIGUOUS" if len(hits) > 1 else "PROBABLE"


def _evaluate(kind, values, projection, stored_places, linked_people, *, registration=None):
    index, stamps = projection
    hits = defaultdict(set)
    overflow = False
    key_hit_sets = []
    key_signals = {"ORGANIZATION_NUMBER", "WEBSITE_DOMAIN"} if kind == "actor" else {"EMAIL", "PHONE"}
    for signal, keys in values.items():
        if signal == "PLACE_CONTEXT":
            continue
        for key in sorted(keys):
            matching = index[signal, key]
            overflow |= len(matching) > MAX_REFERENCES
            if signal in key_signals and matching:
                key_hit_sets.append(matching)
            for pk in sorted(matching)[:MAX_REFERENCES]:
                hits[pk].add(signal)
    for pk, reasons in hits.items():
        if "NAME" in reasons:
            reasons.discard("NAME_VARIANT")
        if values.get("PLACE_CONTEXT", set()) & stored_places[pk]:
            reasons.add("PLACE_CONTEXT")
        if pk in linked_people:
            reasons.add("ACTOR_RELATION")
    outcome = _identity_outcome(kind, hits, overflow, values, key_hit_sets)
    conflicted = set()
    supplied_numbers = values.get("ORGANIZATION_NUMBER")
    if registration is not None and supplied_numbers:
        conflicted = {pk for pk in hits if pk in registration and registration[pk] not in supplied_numbers}
        if conflicted and outcome == "PROBABLE":
            outcome = "CONFLICT"
    priority = {"ORGANIZATION_NUMBER": 8, "EMAIL": 4, "PHONE": 3, "WEBSITE_DOMAIN": 3,
                "ACTOR_RELATION": 2, "PLACE_CONTEXT": 1, "NAME": 1, "NAME_VARIANT": 0}
    ordered = sorted(hits, key=lambda pk: (-sum(priority[signal] for signal in hits[pk]), pk))
    targets = []
    for pk in ordered[:MAX_REFERENCES]:
        target = dict(id=pk, stamp=stamps[pk], signals=sorted(hits[pk]))
        if pk in conflicted:
            target["conflicts"] = ["ORGANIZATION_NUMBER_MISMATCH"]
        targets.append(target)
    return outcome, targets, overflow or len(ordered) > MAX_REFERENCES


def _job_duplicates(basis, inputs):
    ordinals = defaultdict(list)
    for ordinal, candidate in enumerate(basis):
        for signal, values in inputs.get(candidate["key"], {}).items():
            if signal != "PLACE_CONTEXT":
                for value in values:
                    ordinals[candidate["type"], signal, value].append(ordinal)
    return ordinals


def _duplicate_references(candidate, ordinal, values, duplicates):
    matches = defaultdict(set)
    has_more = False
    for signal, keys in values.items():
        for key in keys:
            others = duplicates.get((candidate["type"], signal, key), ())
            has_more |= len(others) > MAX_REFERENCES + 1
            for other in others[:MAX_REFERENCES + 1]:
                if other != ordinal:
                    matches[other].add(signal)
    for reasons in matches.values():
        if "NAME" in reasons:
            reasons.discard("NAME_VARIANT")
    return [dict(ordinal=i, signals=sorted(matches[i])) for i in sorted(matches)[:MAX_REFERENCES]], (
        has_more or len(matches) > MAX_REFERENCES
    )


def _context_groups(target):
    groups = set(target["signals"]) & {"ACTOR_RELATION", "PLACE_CONTEXT"}
    if {"EMAIL", "PHONE"}.intersection(target["signals"]):
        groups.add("CONTACT")
    return groups


def _target_context(stamps, kind, target):
    groups = sorted(_context_groups(target))
    if groups:
        return sha256("".join(stamps[kind, target["id"], group] for group in groups).encode()).hexdigest()
    return None


def _context_stamps(records, *, tenant_id, domain_id):
    watched = set()
    selected = defaultdict(set)
    for record in records:
        kind = record["candidate_kind"]
        for target in record["data"]["targets"]:
            for group in _context_groups(target):
                watched.add((kind, target["id"], group))
                selected[kind, group].add(target["id"])
    if not watched:
        return {}
    hashes = {key: sha256() for key in watched}

    def stamp(kind, group, rows):
        for pk, *context in rows.iterator():
            hashes[kind, pk, group].update(json.dumps(context, default=str, separators=(",", ":")).encode())

    own_people = PersonTenantAssignment.objects.filter(tenant_id=tenant_id).values("person_id")
    from crm.services.organization_archive import visible_assignments
    own_actors = visible_assignments().filter(tenant_id=tenant_id).values("organization_id")
    contact_people = selected["person", "CONTACT"]
    if contact_people:
        contacts = PersonContact.objects.filter(tenant_id=tenant_id, person__sharing_domain_id=domain_id,
                                                person_id__in=own_people, comparison_key__isnull=False)
        for batch in _batches(contact_people):
            stamp("person", "CONTACT", contacts.filter(person_id__in=batch).order_by("pk").values_list(
                "person_id", "id", RawSQL('"crm_personcontact".xmin::text', []),
            ))
    if selected["person", "ACTOR_RELATION"]:
        edges = OrganizationPerson.objects.filter(
            sharing_domain_id=domain_id, status="ACTIVE", organization__sharing_domain_id=domain_id,
            organization_id__in=own_actors, person__sharing_domain_id=domain_id, person_id__in=own_people,
        )
        for batch in _batches(selected["person", "ACTOR_RELATION"]):
            stamp("person", "ACTOR_RELATION", edges.filter(person_id__in=batch).order_by("pk").values_list(
                "person_id", "id", RawSQL('"crm_organizationperson".xmin::text', []), "organization__canonical_write_stamp",
            ))
    for kind, model, entity, own in (("actor", OrganizationPlace, "organization", own_actors),
                                      ("person", PersonPlace, "person", own_people)):
        field = entity + "_id"
        visibility = Q(**{field + "__in": own})
        if kind == "actor":
            visibility |= Q(is_public=True, organization__is_published=True)
        places = model.objects.filter(visibility, sharing_domain_id=domain_id, active=True, place__status="ACTIVE")
        for batch in _batches(selected[kind, "PLACE_CONTEXT"]):
            stamp(kind, "PLACE_CONTEXT", places.filter(**{field + "__in": batch}).order_by("pk").values_list(
                field, "id", "revision", "place__revision",
            ))
    return {key: value.hexdigest() for key, value in hashes.items()}


def _batches(ids):
    ids = sorted(ids)
    for offset in range(0, len(ids), 2000):
        yield ids[offset:offset + 2000]


def changed_targets(records, *, tenant_id, domain_id, per_ordinal=False):
    expected = {"actor": set(), "person": set()}
    for record in records:
        if record["candidate_kind"] in expected:
            for target in record["data"]["targets"]:
                expected[record["candidate_kind"]].add(target["id"])
    context = _context_stamps(records, tenant_id=tenant_id, domain_id=domain_id)
    current_stamps = {}
    for kind, model in (("actor", Organization), ("person", Person)):
        for batch in _batches(expected[kind]):
            current = model.objects.filter(sharing_domain_id=domain_id, pk__in=batch)
            if model is Organization:
                from crm.services.organization_archive import unavailable_ids
                current = current.exclude(pk__in=unavailable_ids(tenant_id))
            current_stamps.update({(kind, pk): str(stamp) for pk, stamp in current.values_list("pk", "canonical_write_stamp")})
    changed = set()
    for record in records:
        kind = record["candidate_kind"]
        for target in record["data"]["targets"]:
            key = kind, target["id"]
            if (current_stamps.get(key) != target["stamp"]
                    or target.get("context_stamp") != _target_context(context, kind, target)):
                # A fresh choice on one row must not refresh or invalidate a
                # different row's older contact, place or relationship evidence.
                changed.add((record["ordinal"], target["id"]) if per_ordinal else key)
    return changed


def evaluate(basis, *, tenant_id, domain_id):
    """Read one consistent database snapshot without locking CRM rows."""
    if connection.in_atomic_block:
        raise RuntimeError("Matching requires a read-only snapshot of its own")
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cursor.execute("SET LOCAL statement_timeout='30s'")
        return compare(basis, tenant_id=tenant_id, domain_id=domain_id)


def compare(basis, *, tenant_id, domain_id):
    """For a worker snapshot or the authorized review transaction already in progress."""
    records = list(_evaluate_basis(basis, tenant_id=tenant_id, domain_id=domain_id))
    contexts = _context_stamps(records, tenant_id=tenant_id, domain_id=domain_id)
    for record in records:
        for target in record["data"]["targets"]:
            context = _target_context(contexts, record["candidate_kind"], target)
            if context is not None:
                target["context_stamp"] = context
    return records


def _evaluate_basis(basis, *, tenant_id, domain_id):
    """The caller must fence access before entering and before persisting the result."""
    inputs, related_actors = _inputs(basis)
    duplicates = _job_duplicates(basis, inputs)
    actor_keys = _key_union(inputs, (key for key in inputs if key.startswith("actor:")))
    person_keys = _key_union(inputs, (key for key in inputs if key.startswith("person:")))
    registration = {}
    actors = _crm_profiles(Organization, "name", domain_id, actor_keys, registration=registration, tenant_id=tenant_id)
    people = _crm_profiles(Person, "full_name", domain_id, person_keys)
    own_people = PersonTenantAssignment.objects.filter(tenant_id=tenant_id).values("person_id")
    from crm.services.organization_archive import visible_assignments
    own_actors = visible_assignments().filter(tenant_id=tenant_id).values("organization_id")
    _stored_contacts(people, person_keys, tenant_id=tenant_id, domain_id=domain_id, own_people=own_people)
    actor_places = _stored_places(OrganizationPlace, "organization", actors[1].keys(), domain_id=domain_id,
                                 own=own_actors, include_public=True)
    person_places = _stored_places(PersonPlace, "person", people[1].keys(), domain_id=domain_id,
                                  own=own_people, include_public=False)
    results, anchored_actors = {}, {}
    for ordinal, candidate in enumerate(basis):
        if candidate["type"] == "actor" and not candidate.get("excluded"):
            result = _evaluate("actor", inputs[candidate["key"]], actors, actor_places, (), registration=registration)
            results[ordinal] = result
            if result[0] == "IDENTITY_CONTEXT" and not candidate["problems"]:
                identity = next(target for target in result[1] if "ORGANIZATION_NUMBER" in target["signals"])
                anchored_actors[candidate["key"]] = identity["id"]
    links = defaultdict(set)
    for actor_id, person_id in OrganizationPerson.objects.filter(
        sharing_domain_id=domain_id, status="ACTIVE", organization__sharing_domain_id=domain_id,
        organization_id__in=own_actors, person__sharing_domain_id=domain_id, person_id__in=own_people,
    ).filter(organization_id__in=set(anchored_actors.values())).values_list("organization_id", "person_id").iterator():
        links[actor_id].add(person_id)
    for ordinal, candidate in enumerate(basis):
        kind, key = candidate["type"], candidate["key"]
        if candidate.get("excluded"):
            yield dict(ordinal=ordinal, candidate_kind=kind, outcome="SOURCE_EXCLUDED", data={
                "targets": [], "targets_truncated": False, "source_duplicates": [],
                "source_duplicates_truncated": False, "problems": [], "proposed_action": "EXCLUDE",
            })
            continue
        if kind == "person":
            linked = set().union(*(links[anchored_actors[actor]] for actor in related_actors[key] if actor in anchored_actors))
            results[ordinal] = _evaluate(kind, inputs[key], people, person_places, linked)
        outcome, targets, targets_truncated = results.get(ordinal, ("REFERENCE_ONLY", [], False))
        same_job, duplicates_truncated = _duplicate_references(candidate, ordinal, inputs.get(key, {}), duplicates)
        problems = {p["code"] for p in candidate["problems"]}
        if kind == "actor" and candidate["fields"].get("org_number") and "ORGANIZATION_NUMBER" not in inputs[key]:
            problems.add("INVALID_ORGANIZATION_NUMBER")
        if same_job:
            problems.add("POSSIBLE_SOURCE_DUPLICATE")
        if problems - {"POSSIBLE_SOURCE_DUPLICATE"}:
            outcome = "CONFLICT"
        action = {"NO_MATCH": "CONSIDER_NEW", "REFERENCE_ONLY": "REVIEW_REFERENCE"}.get(outcome, "REVIEW_IDENTITY")
        if same_job or problems:
            action = "RESOLVE_SOURCE"
        yield dict(ordinal=ordinal, candidate_kind=kind, outcome=outcome, data={
            "targets": targets, "targets_truncated": targets_truncated,
            "source_duplicates": same_job, "source_duplicates_truncated": duplicates_truncated,
            "problems": sorted(problems), "proposed_action": action,
        })
