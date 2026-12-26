"""Prepare a new isolated test database for import-completion-live.spec.ts."""

import json
import os
from uuid import uuid4

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django

django.setup()
from django.conf import settings
from django.db import connection

from crm.models import ImportJob, Tenant
from crm.services.import_v2 import analysis, jobs, review
from crm.test_contact_writes import ContactWriteTests
from crm.test_import_v2_start import package

db = connection.settings_dict
if (
    os.getenv("IMPORT_COMPLETION_E2E") != "synthetic-only"
    or db["HOST"] != "127.0.0.1" or db["NAME"] not in {"kn_dec_ux_final", "kn_dec_ux_rerun"} or db["PORT"] != "55446"
    or settings.IMPORT_V2_ENRICHMENT_FETCH_ENABLED or settings.IMPORT_V2_IMAGE_NETWORK_ENABLED
):
    raise RuntimeError("Requires the isolated PostgreSQL 16 test database with no provider traffic.")
with connection.cursor() as cursor:
    cursor.execute("SELECT current_setting('server_version_num')::int / 10000")
    if cursor.fetchone() != (16,):
        raise RuntimeError("Expected PostgreSQL 16.")
if ImportJob.objects.exists() or Tenant.objects.exists():
    raise RuntimeError("Use a new, empty test database.")
fixture = ContactWriteTests()
fixture.setUp()
user, tenant = fixture.user, fixture.tenant
user.is_superuser = user.is_staff = False
user.set_password("synthetic-import-only")
user.save()
scope = dict(user_id=user.pk, tenant_id=tenant.pk)


def seed(name, rows, approve=True):
    job = jobs.create(
        operation_id=uuid4(), branch="PACKAGE", content=package(rows), format="XLSX",
        settings_value=dict(name=name, reviewer_id=user.pk, enrichment="NONE", phone_country=""),
        target_tenant_id=tenant.pk, **scope,
    )
    analysis.start(job_id=job["id"], expected_revision=job["revision"], operation_id=uuid4(), **scope)
    while analysis.run_one():
        pass
    if approve:
        for ordinal, _ in enumerate(job["payload"]["candidates"]):
            review.save(job_id=job["id"], revision=job["revision"], ordinal=ordinal, command={"type": "APPROVE"},
                        operation_id=uuid4(), expected_revision=0, **scope)
    return job["id"]


public = seed("Kulturkontakter", {
    "AKTØRER": [{"actor_source_id": str(i), "name": label, "is_published": "true"}
                for i, label in enumerate(["Fjordfestivalen", "Kysten Jazzklubb", "Samspill Kontor"])],
    "PERSONER": [{"person_source_id": "p", "full_name": "Saga Lund"}],
    "KOBLINGER": [{"link_source_id": "r", "person_source_id": "p", "actor_source_id": "0",
                   "role": "Artist", "title": "Produsent", "status": "ACTIVE", "publish_person": "true"}],
})
private = seed("Interne oppføringer", {"AKTØRER": [{"actor_source_id": "a", "name": "Scene Vest"}]})
incomplete = seed("Til avklaring", {"AKTØRER": [{"actor_source_id": "b", "name": "Scene Nord"}]}, False)
image = seed("Visuell profil", {"AKTØRER": [{"actor_source_id": "c", "name": "Scene Logo",
                                            "is_published": "true"}]}, False)
print(json.dumps(dict(public=public, private=private, incomplete=incomplete, image=image)))
