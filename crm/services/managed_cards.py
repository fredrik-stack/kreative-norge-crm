"""Private card fields for the assignments already authorized by list_profiles."""
from collections import Counter, defaultdict

from django.conf import settings
from django.db.models import F

from crm.models import (ContactDomainAuthority, OrganizationPerson, OrganizationPersonContactPublication,
                        PersonContact, Tenant)
from crm.services import sharing_access as access
from crm.services.organization_archive import visible_assignments
from crm.services.phone_writes import phone_country_calling_code_hint, phone_dial_uri


def _location_label(legacy, link, place):
    # The initial mapping retained the exact original string on the link.
    # Only restore a spelling that is actually a name of this same place.
    source = (legacy or "").strip()
    if (source and link.raw_text.strip() == source
            and link.place_id == place.pk):
        for name in [place.name, *place.aliases]:
            if name.casefold() == source.casefold():
                return name if source.isupper() else source
    return place.name


def _locations(ctx, kind, entities):
    from . import place_relations, places
    from .managed_profiles import ManagedProfileError

    if not settings.PLACE_READ_ENABLED or not access.assess_access(
            **ctx, capability=access.Capability.READ_PLACES).allowed:
        return {}
    model, links, field, legacy = place_relations.CASES[kind]
    scope = dict(sharing_domain_id=ctx["sharing_domain_id"])
    all_text = dict(model.objects.filter(pk__in=entities, **scope).values_list("id", legacy))
    labels, terms = defaultdict(dict), defaultdict(list)
    rows = links.objects.filter(**scope, **{field+"__in": entities}).select_related("place")
    mapped = set()
    for link in rows.order_by("-is_primary", "id"):
        key = getattr(link, field)
        mapped.add(key)
        if not link.active:
            continue
        try:
            place = places.resolve(link.place)
        except places.PlaceError as exc:
            raise ManagedProfileError("INVALID_PLACE") from exc
        if place.status == "ACTIVE":
            label = _location_label(all_text[key], link, place)
            labels[key].setdefault(place.pk, (label, place))
            terms[key].extend([place.name, place.municipality, link.raw_text, *place.aliases,
                               link.place.name, *link.place.aliases])
    result = {}
    for key, original in all_text.items():
        places_for_profile = list(labels[key].values())
        short = places_for_profile[0][0] if places_for_profile else "" if key in mapped else original or ""
        frequencies = Counter(label.casefold() for label, _ in places_for_profile)
        names = []
        for label, place in places_for_profile:
            if frequencies[label.casefold()] > 1:
                context = dict.fromkeys(part for part in (place.municipality, place.region, place.country_code)
                                        if part and part.casefold() != label.casefold())
                label += " (" + ", ".join(context) + ")"
            names.append(label)
        result[key] = {"place_text": short, "place_names": names or ([short] if short else []),
                       "place_search": " ".join(dict.fromkeys(filter(None, [original, *terms[key]])))}
    return result


def _people(ctx, people):
    tenant, domain = ctx["tenant_id"], ctx["sharing_domain_id"]
    default = Tenant.objects.values_list("default_phone_region", flat=True).get(pk=tenant)
    cards = {pk: {"contacts": [], "relations": []} for pk in people}
    channels = PersonContact.objects.filter(person_id__in=people, person__sharing_domain_id=domain,
                                             tenant_id=F("person__tenant_id"))
    for item in channels.order_by("type", "-is_primary", "id"):
        cards[item.person_id]["contacts"].append({
            "id": item.pk, "type": item.type, "value": item.value, "is_primary": item.is_primary,
            "phone_dial_uri": phone_dial_uri(item.normalized_value) if item.type == "PHONE" else None,
            "phone_country_calling_code_hint": phone_country_calling_code_hint(
                normalization_region=item.normalization_region, default_region=default) if item.type == "PHONE" else None,
        })
    actors = visible_assignments().filter(tenant_id=tenant, organization__sharing_domain_id=domain)
    edges = OrganizationPerson.objects.filter(
        sharing_domain_id=domain, person_id__in=people, person__sharing_domain_id=domain,
        organization_id__in=actors.values("organization_id"),
    )
    # The old channel.is_public and Person.title are not data sources after 6B.
    selections = OrganizationPersonContactPublication.objects.filter(
        organization_person_id__in=edges.values("id"),
        contact__person_id=F("organization_person__person_id"),
        contact__tenant_id=F("organization_person__person__tenant_id"))
    from .contact_writes import office_emails
    preferences = office_emails(ctx, people)
    chosen = defaultdict(list)
    for edge_id, channel_id in selections.order_by("contact_id").values_list("organization_person_id", "contact_id"):
        chosen[edge_id].append(channel_id)
    rows = edges.order_by("organization__name", "organization_id").values(
        "id", "person_id", "organization_id", "status", "publish_person", "role", "title",
        organization_name=F("organization__name"), actor_published=F("organization__is_published"))
    for row in rows:
        person = row.pop("person_id")
        emails = {c["id"] for c in cards[person]["contacts"] if c["type"] == "EMAIL"}
        row["preferred_email_ids"] = [pk for pk in preferences.get(row["id"], ()) if pk in emails]
        cards[person]["relations"].append({**row, "public_contact_ids": chosen[row["id"]]})
    return cards


def details(ctx, kind, ids):
    fields = _locations(ctx, kind, ids)
    if (kind == "person" and settings.CONTACT_WRITER_ENABLED is True and
            ContactDomainAuthority.objects.filter(sharing_domain_id=ctx["sharing_domain_id"]).exists()):
        for pk, values in _people(ctx, ids).items():
            fields.setdefault(pk, {}).update(values)
    return fields


def actor_preview(ctx, actor):
    """Saved selections only, within an already authorized Editor profile."""
    from crm.models import OrganizationPlace, PersonTenantAssignment
    from . import contact_public, place_public
    from .images.projection import project_public_image
    domain = ctx["sharing_domain_id"]
    preview = {"places": [], "people": [], "image": None}
    if (settings.PLACE_READ_ENABLED and settings.STRUCTURED_PLACE_PUBLIC_ENABLED
            and place_public.authoritative(actor)):
        links = place_public.link_query(OrganizationPlace).filter(organization=actor, sharing_domain_id=domain)
        preview["places"] = [p["label"] for p in place_public.project_links(domain, links)]
    if settings.PUBLIC_IMAGE_API_SCHEMA_ENABLED and actor.is_published:
        image = project_public_image(actor).projection
        if image.kind != "system_fallback":
            preview["image"] = {"url": image.square.url, "alt": image.alt_text, "credit": image.credit}
    if (settings.CONTACT_WRITER_ENABLED and settings.CONTACT_PUBLIC_PROJECTION_ENABLED
            and ContactDomainAuthority.objects.filter(sharing_domain_id=domain).exists()):
        assigned = PersonTenantAssignment.objects.filter(tenant_id=ctx["tenant_id"]).values("person_id")
        edges = contact_public.target_edges().filter(organization=actor, sharing_domain_id=domain,
                                                     person_id__in=assigned)
        rows = []
        for edge in edges:
            selected = sorted(edge._contact_target_publications, key=lambda p: contact_public.html_order_key(
                p.contact.type, p.contact.is_primary, p.contact_id))
            rows.append(dict(status=edge.status, publish_person=edge.publish_person, full_name=edge.person.full_name,
                             title=edge.title, role=edge.role, selected_contacts=[
                                 dict(type=p.contact.type, value=p.contact.value, comparison_key=p.contact.comparison_key,
                                      normalized_value=p.contact.normalized_value)
                                 for p in selected if p.contact.person_id == edge.person_id]))
        if actor.is_published:
            projected = contact_public.project_people(actor_published=True, rows=rows, ordered=True)
            preview["people"] = [dict(person_id=edge.person_id, **person)
                                 for edge, person in zip(edges, projected, strict=True)]
    return preview
