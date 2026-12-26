"""Private card fields for the assignments already authorized by list_profiles."""
from collections import defaultdict

from django.conf import settings
from django.db.models import F

from crm.models import (ContactDomainAuthority, OrganizationPerson, OrganizationPersonContactPublication,
                        PersonContact, Tenant)
from crm.services import sharing_access as access
from crm.services.organization_archive import visible_assignments
from crm.services.phone_writes import phone_country_calling_code_hint, phone_dial_uri


def _locations(ctx, kind, entities):
    from . import place_relations, places
    from .managed_profiles import ManagedProfileError

    if not settings.PLACE_READ_ENABLED or not access.assess_access(
            **ctx, capability=access.Capability.READ_PLACES).allowed:
        return {}
    model, links, field, legacy = place_relations.CASES[kind]
    scope = dict(sharing_domain_id=ctx["sharing_domain_id"])
    all_text = dict(model.objects.filter(pk__in=entities, **scope).values_list("id", legacy))
    names = defaultdict(list)
    rows = links.objects.filter(**scope, **{field+"__in": entities}, active=True).select_related("place")
    for link in rows.order_by("-is_primary", "id"):
        try:
            place = places.resolve(link.place)
        except places.PlaceError as exc:
            raise ManagedProfileError("INVALID_PLACE") from exc
        if place.status == "ACTIVE":
            names[getattr(link, field)].extend((place.name, place.municipality))
    return {key: " · ".join(dict.fromkeys(filter(None, [*names[key], text]))) for key,text in all_text.items()}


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
    chosen = defaultdict(list)
    for edge_id, channel_id in selections.order_by("contact_id").values_list("organization_person_id", "contact_id"):
        chosen[edge_id].append(channel_id)
    rows = edges.order_by("organization__name", "organization_id").values(
        "id", "person_id", "organization_id", "status", "publish_person", "role", "title",
        organization_name=F("organization__name"), actor_published=F("organization__is_published"))
    for row in rows:
        person = row.pop("person_id")
        cards[person]["relations"].append({**row, "public_contact_ids": chosen[row["id"]]})
    return cards


def details(ctx, kind, ids):
    fields = {pk: {"place_text": label} for pk, label in _locations(ctx, kind, ids).items()}
    if (kind == "person" and settings.CONTACT_WRITER_ENABLED is True and
            ContactDomainAuthority.objects.filter(sharing_domain_id=ctx["sharing_domain_id"]).exists()):
        for pk, values in _people(ctx, ids).items():
            fields.setdefault(pk, {}).update(values)
    return fields
