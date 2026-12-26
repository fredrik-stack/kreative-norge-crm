"""Isolated PostgreSQL 16 and image safety fixture for import-volume-live.spec.ts."""

import argparse
from datetime import timedelta
import os
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django

django.setup()
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import override_settings
from django.utils import timezone

from crm.models import ImportJob, Tenant
from crm.services.domain_backfill import database_identity
from crm.services.import_v2 import jobs
from crm.test_contact_writes import ContactWriteTests
from crm.test_import_v2_start import package


def verify():
    db = connection.settings_dict
    if (
        os.getenv("IMPORT_VOLUME_E2E") != "synthetic-only" or not settings.DEBUG
        or db["HOST"] != "127.0.0.1" or db["NAME"] != "kn_dec_ux_perf" or str(db["PORT"]) != "55446"
        or settings.IMPORT_V2_ENRICHMENT_FETCH_ENABLED or settings.IMPORT_V2_IMAGE_NETWORK_ENABLED
        or settings.IMPORT_WORKER_ENVIRONMENT not in ("", "synthetic") or settings.IMPORT_WORKER_DATABASE_IDENTITY
    ):
        raise RuntimeError("Requires the isolated PostgreSQL 16 test database with no provider traffic.")
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('server_version_num')::int / 10000")
        if cursor.fetchone() != (16,):
            raise RuntimeError("Expected PostgreSQL 16.")
    directory = Path(os.environ["IMPORT_VOLUME_DIR"]).resolve(strict=True)
    if not directory.is_dir() or directory.stat().st_mode & 0o077:
        raise RuntimeError("A private test directory is required.")
    return directory


def seed(directory):
    if ImportJob.objects.exists() or Tenant.objects.exists() or any(directory.iterdir()):
        raise RuntimeError("Use a new, empty test database and directory.")
    fixture = ContactWriteTests()
    fixture.setUp()
    user = fixture.user
    user.is_superuser = user.is_staff = False
    user.set_password("synthetic-import-only")
    user.save()
    for size in (100, 500):
        rows = [
            dict(actor_source_id=str(i), name=f"Konsertscene {size} {i:03d}", is_published="true" if i == size else "false")
            for i in range(1, size + 1)
        ]
        with (directory / f"volum-{size}.xlsx").open("xb") as output:
            output.write(package({"AKTØRER": rows}))
    print(database_identity())


def verify_result():
    from crm.models import ImportCompletion, ImportReviewRevision, Organization, OrganizationImageRelease

    sizes = set()
    ids = set()
    for receipt in ImportCompletion.objects.all():
        size = receipt.result["counts"]["approved"]
        actors = {profile["id"] for profile in receipt.result["profiles"]}
        if (
            size not in (100, 500) or size in sizes or len(actors) != size or actors & ids
            or ImportReviewRevision.objects.filter(job_id=receipt.job_id, status="APPROVED").count() != size
            or Organization.objects.filter(pk__in=actors).count() != size
            or Organization.objects.filter(pk__in=actors, is_published=True).count() != 1
            or OrganizationImageRelease.objects.filter(organization_id__in=actors).count() != 1
            or set(receipt.deliveries.filter(completed_at__isnull=False).values_list("ordinal", flat=True)) != {-1, size - 1}
            or len(receipt.deliveries.get(ordinal=-1).report["rows"]) != size
        ):
            raise RuntimeError("The database does not match the expected volume result.")
        sizes.add(size)
        ids.update(actors)
    if sizes != {100, 500}:
        raise RuntimeError("Expected both completed jobs.")
    print(f"Verified {len(ids)} unique synthetic actors, two reports and two approved public image releases.")


def notice(tenant, user):
    from crm.services.import_v2 import retention

    if ImportJob.objects.exclude(status="COMPLETED").exists():
        raise RuntimeError("Prepare a single inactivity test after both volume jobs have completed.")
    with patch("django.utils.timezone.now", return_value=timezone.now() - timedelta(days=95)):
        sample = jobs.create(
            user_id=user.pk, tenant_id=tenant.pk, target_tenant_id=tenant.pk, operation_id=uuid4(),
            branch="PACKAGE", format="XLSX",
            content=package({"AKTØRER": [dict(actor_source_id="demo", name="Sommermusikk")]}),
            settings_value=dict(name="Sommermusikk", reviewer_id=user.pk, enrichment="NONE", phone_country=""),
        )
    if retention.notify() != 1:
        raise RuntimeError("Expected a single inactivity notice.")
    print(sample["id"])


def serve(directory):
    # The synthetic image safety ledger and anchor are local to this test server.
    from crm import test_managed_images as fixture

    ledger = fixture.PublicImageSafetyLedger(directory / "ledger.sqlite3")
    ledger.initialize()
    ledger.upgrade_schema_v2()
    anchor = fixture.workflow.InProcessAnchor()
    identifier = fixture.workflow.IN_PROCESS_REPOSITORY_ID
    fixture.anchor_current_head(ledger, anchor, expected_repository_id=identifier)
    bridge = fixture.workflow.InProcessSafetyBridgeClient(fixture.SafetyBridgeOperations(
        ledger=ledger, anchor_backend=anchor, expected_repository_id=identifier))
    for module in ("releases", "projection", "serving", "safety_guards", "publication"):
        patch(f"crm.services.images.{module}.ImageSafetyBridgeClient", return_value=bridge).start()
    with override_settings(
        IMAGE_ASSET_FEATURE_ENABLED=True, PUBLIC_IMAGE_RELEASE_MATERIALIZATION_ENABLED=True,
        PUBLIC_IMAGE_SERVING_ENABLED=True, PUBLIC_IMAGE_PROJECTION_ENABLED=True, PUBLIC_IMAGE_API_SCHEMA_ENABLED=True,
        PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED=True, PUBLIC_IMAGE_TAKEDOWN_ENABLED=True,
        PUBLIC_SITE_ORIGIN="https://public.example.no", PUBLIC_MEDIA_ORIGIN="https://media.example.no",
    ):
        call_command("runserver", "127.0.0.1:8286", use_reloader=False, verbosity=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("seed", "serve", "verify", "notice"))
    args = parser.parse_args()
    directory = verify()
    if args.mode == "seed":
        seed(directory)
    else:
        tenant = Tenant.objects.get()
        user = get_user_model().objects.get(username="synthetic", is_superuser=False, is_staff=False)
        if tenant.slug != "synthetic":
            raise RuntimeError("Expected a synthetic test office.")
        if args.mode == "serve":
            serve(directory)
        elif args.mode == "verify":
            verify_result()
        else:
            notice(tenant, user)
