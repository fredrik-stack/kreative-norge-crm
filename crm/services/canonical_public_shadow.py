"""Private operator-only, READ ONLY pre-cutover evidence. Never an apply plan."""
from django.core.management.base import CommandError
from django.db import connection
from django.db.models import Q
from django.utils import timezone
from rest_framework.request import Request
from rest_framework.test import APIRequestFactory

from crm.models import (
    Organization, OrganizationTenantAssignment,
    SharedEditorialTag, SharedOrganizationTag, SharedPersonTag,
    LegacyEditorialTagMapping, SharingDomain, SharingDomainAuthority, Tag, Tenant,
)
from crm.services.domain_backfill import _hash, _mapping
from crm.services.editorial_tag_mapping import boundary, require_context
from crm.services.canonical_public import _mode


def _payload(domain, mode):
    from crm.views_public import PublicActorPublicViewSet
    from crm.serializers_public import PublicActorSerializer
    token = _mode.set(mode)
    try:
        request = Request(APIRequestFactory().get("/api/public/actors/"))
        view = PublicActorPublicViewSet()
        view.request = request
        view.action = "list"
        queryset = view.get_queryset().filter(sharing_domain_id=domain)
        return list(PublicActorSerializer(queryset, many=True, context={"request": request, "view": view}).data)
    finally:
        _mode.reset(token)


def shadow(scope, **context):
    scope = _mapping(scope)
    with boundary(True):
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cursor.execute("SET LOCAL lock_timeout='2s'")
            cursor.execute("SET LOCAL statement_timeout='30s'")
        require_context(**context)
        domain = scope["domain"]["id"]
        domains = list(SharingDomain.objects.filter(Q(pk=domain) | Q(slug=scope["domain"]["slug"])).values("id", "slug", "name"))
        tenants = list(Tenant.objects.filter(
            Q(pk__in=[row["id"] for row in scope["tenants"]]) | Q(sharing_domain_id=domain),
        ).order_by("pk").values("id", "slug", "name", "sharing_domain_id"))
        if domains != [scope["domain"]] or tenants != [dict(row, sharing_domain_id=domain) for row in scope["tenants"]]:
            raise CommandError("CANONICAL_PUBLIC_SCOPE_MISMATCH")
        with connection.cursor() as cursor:
            cursor.execute("SELECT crm_tag_cutover_ready(%s)", [domain])
            ready = cursor.fetchone()[0]
        blockers = []
        managed = SharingDomainAuthority.objects.filter(sharing_domain_id=domain).exists()
        if managed:
            blockers.append("ALREADY_MANAGED")
        elif not ready:
            blockers.append("TAG_SOURCE_OR_TARGET_REQUIRES_RECONCILIATION")
        actors = Organization.objects.filter(tenant_id__in=[row["id"] for row in scope["tenants"]], is_published=True)
        valid_ids = OrganizationTenantAssignment.objects.filter(
            tenant__sharing_domain_id=domain, organization__sharing_domain_id=domain,
        ).values("organization_id")
        if actors.exclude(pk__in=valid_ids).exists() or actors.exclude(sharing_domain_id=domain).exists():
            blockers.append("PUBLIC_SCOPE_INVALID")
        mappings = list(LegacyEditorialTagMapping.objects.filter(target__sharing_domain_id=domain).order_by("source_id").values())
        targets = list(SharedEditorialTag.objects.filter(sharing_domain_id=domain).order_by("name", "pk").values("id", "name", "slug"))
        sources = list(Tag.objects.filter(tenant__sharing_domain_id=domain).order_by("pk").values("id", "tenant_id", "name", "slug"))
        links = {}
        for label, model in (("organization", SharedOrganizationTag), ("person", SharedPersonTag)):
            links[label] = list(model.objects.filter(tag__sharing_domain_id=domain).order_by(label + "_id", "tag_id").values_list(label + "_id", "tag_id"))
        legacy_payload = target_payload = []
        matched = False
        if not blockers:
            legacy_payload = _payload(domain, False)
            target_payload = _payload(domain, True)
            by_source = {row["source_id"]: row["target_id"] for row in mappings}
            expected = []
            for row in legacy_payload:
                ids = {by_source[tag["id"]] for tag in row["tags"]}
                expected.append(dict(row, tags=[tag for tag in targets if tag["id"] in ids]))
            matched = expected == target_payload
            if not matched:
                blockers.append("PUBLIC_PROJECTION_DIFFERENCE")
        sources_by_id = {row["id"]: row for row in sources}
        summary = {
            "sources": len(sources), "target_concepts": len(targets),
            "approved_sources": len(mappings),
            "unclassified_sources": len({row["id"] for row in sources} - {row["source_id"] for row in mappings}),
            "changed_or_missing_sources": sum(
                {"id": row["source_id"], "tenant_id": row["source_tenant_id"], "name": row["source_name"], "slug": row["source_slug"]}
                != sources_by_id.get(row["source_id"])
                for row in mappings
            ),
            "organization_links": len(links["organization"]), "person_links": len(links["person"]),
            "published_actors": actors.count(), "projection_matches_approved_mapping": matched,
            "activation_allowed": False,
        }
        plan = {"context": context, "scope": scope, "measured_at": timezone.now().isoformat(),
                "sources": sources, "mappings": mappings, "targets": targets, "links": links,
                "legacy_public": legacy_payload, "target_public": target_payload,
                "blockers": sorted(blockers), "summary": summary}
        # Whole-plan evidence is private. Never print individual IDs/hash values.
        plan["digest"] = _hash(plan)
        return {"state": "BLOCKED" if blockers else "SHADOW_MATCH", "writes": 0, "plan": plan}
