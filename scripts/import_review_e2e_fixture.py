"""Seed the approved 7C journeys in an empty, dedicated local PostgreSQL 16 database."""

import json
import os
from uuid import uuid4

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django

django.setup()

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection

from crm.models import ImportJob, Organization, Person, TenantMembership
from crm.services.import_v2 import analysis, jobs
from crm.test_import_v2_start import package
from crm.test_phase6a1_foundation import fixture_bound
from crm.test_places import PlaceTests


ci_db = connection.settings_dict
if (
    os.getenv("IMPORT_REVIEW_E2E") != "synthetic-only"
    or ci_db["HOST"] != "127.0.0.1" or ci_db["PORT"] != "55436" or ci_db["NAME"] != "kn_7c_browser"
    or settings.IMPORT_V2_ENRICHMENT_FETCH_ENABLED or settings.IMPORT_V2_IMAGE_NETWORK_ENABLED
):
    raise RuntimeError("Use the explicitly named local synthetic 7C database with provider gates off")
with connection.cursor() as cursor:
    cursor.execute("SELECT current_setting('server_version_num')::int / 10000")
    if cursor.fetchone() != (16,):
        raise RuntimeError("Expected isolated PostgreSQL 16")
if os.getenv("IMPORT_REVIEW_E2E_APPEND") == "synthetic-only":
    user = get_user_model().objects.get(username="place-synthetic", is_staff=False, is_superuser=False)
    membership = TenantMembership.objects.select_related("tenant").get(user=user, is_active=True)
    tenant = membership.tenant
    existing = Organization.objects.get(tenant=tenant, name="Nordlys Verksted", org_number="123456785")
    if not user.check_password("synthetic-import-only") or Person.objects.exists() or Organization.objects.count() != 1:
        raise RuntimeError("Expected exactly the synthetic review profiles")
else:
    if ImportJob.objects.exists() or Organization.objects.exists() or Person.objects.exists():
        raise RuntimeError("Fixture requires an empty database")
    fixture = PlaceTests()
    fixture.setUp()
    user, tenant = fixture.user, fixture.tenant
    user.is_superuser = False
    user.is_staff = False
    user.set_password("synthetic-import-only")
    user.save()
    existing = fixture_bound(
        Organization, tenant=tenant, sharing_domain=fixture.domain, name="Nordlys Verksted",
        org_number="123456785", website_url="https://original.example.invalid",
    )
ctx = {"user_id": user.pk, "tenant_id": tenant.pk}


def seed(count):
    actors = [
        {"actor_source_id": "nordlys", "name": "Nordlys Verksted", "org_number": "987654325",
         "website": "https://nordlys.example.invalid", "is_published": "false"},
        {"actor_source_id": "bilde", "name": "Bildeverkstedet", "description": "Syntetisk aktør med bildevalg"},
        {"actor_source_id": "nordlys", "name": "Nordlys Verksted", "website": "https://verksted.example.invalid"},
    ]
    people = [
        {"person_source_id": "saga", "full_name": "Saga Lund", "contact_source_id": "saga-phone",
         "contact_type": "PHONE", "contact_value": "41234567"},
        {"person_source_id": "saga", "full_name": "Saga Lund", "contact_source_id": "saga-email",
         "contact_type": "EMAIL", "contact_value": "saga@example.invalid", "contact_primary": "true"},
    ]
    links = [{"link_source_id": "saga-nordlys", "actor_source_id": "nordlys", "person_source_id": "saga",
              "role": "Musiker", "status": "ACTIVE", "publish_person": "false",
              "contact_source_id": "saga-email", "publish_contact": "false"}]
    places = [{"place_assignment_source_id": "vik", "entity_type": "actor", "entity_source_id": "nordlys",
               "original_place_value": "Vik", "country_code": "NO", "is_primary": "true"}]
    actors += [{"actor_source_id": f"fixture-{index}", "name": f"Syntetisk aktør {index:03d}"} for index in range(count - 5)]
    state = jobs.create(
        **ctx, operation_id=uuid4(), content=package({"AKTØRER": actors, "PERSONER": people, "KOBLINGER": links, "STEDER": places}),
        format="XLSX", branch="PACKAGE", target_tenant_id=tenant.pk,
        settings_value={"name": f"Syntetisk gjennomgang · {count} kandidater", "reviewer_id": user.pk,
                        "phone_country": "", "enrichment": "NONE"},
    )
    analysis.start(**ctx, job_id=state["id"], expected_revision=state["revision"], operation_id=uuid4())
    while analysis.run_one():
        pass
    status = analysis.status(**ctx, job_id=state["id"])["analysis"]
    assert status["status"] == "COMPLETED" and status["candidates"] == count
    return {"job": state["id"], "revision": state["revision"], "candidates": count}


print(json.dumps({"synthetic_only": True, "user": user.username, "tenant": tenant.pk,
                  "jobs": [seed(100), seed(500)], "existing_actor": existing.pk}))
