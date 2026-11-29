"""Real Chromium against isolated synthetic Django LiveServer data, opt-in in E2E CI."""
import os
import shutil
import subprocess
from pathlib import Path
from unittest import skipUnless

from django.conf import settings
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.db import connection, transaction
from django.test import override_settings

from crm import test_shared_editorial_tags as fixtures
from crm.models import InternalTag, Organization, OrganizationTenantAssignment, SharedOrganizationTag, SharingDomainAuthority
from crm.test_phase6a1_foundation import fixture_assignment


@skipUnless(os.getenv("RUN_CANONICAL_PUBLIC_BROWSER") == "1", "Runs in the browser CI job with installed Chromium")
@override_settings(
    SECURE_SSL_REDIRECT=False, CANONICAL_PUBLIC_PROJECTION_ENABLED=True,
    PUBLIC_IMAGE_API_SCHEMA_ENABLED=False, PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED=False,
    PUBLIC_IMAGE_PROJECTION_ENABLED=False, PUBLIC_IMAGE_SERVING_ENABLED=False,
    PUBLIC_IMAGE_RELEASE_MATERIALIZATION_ENABLED=False,
)
class CanonicalPublicBrowserTests(StaticLiveServerTestCase):
    host = "127.0.0.1"
    plan = fixtures.EditorialTagTests.plan
    apply = fixtures.EditorialTagTests.apply
    auth = fixtures.EditorialTagTests.auth

    def setUp(self):
        super().setUp()
        fixtures.EditorialTagTests.setUp(self)
        self.apply();self.auth()
        from crm.test_cutover_helpers import prepare_synthetic_cutover
        prepare_synthetic_cutover(self.domain)
        self.actor = self.orgs[1]  # Legacy Tag PK differs from the merged shared concept PK.
        Organization.objects.filter(pk=self.actor.pk).update(name="Canonical browser actor", is_published=True)
        if not OrganizationTenantAssignment.objects.filter(organization=self.actor,tenant=self.actor.tenant).exists():
            fixture_assignment(OrganizationTenantAssignment, organization=self.actor, tenant=self.actor.tenant)
        fixture_assignment(OrganizationTenantAssignment, organization=self.actor, tenant=self.tenants[0])
        secret = InternalTag.objects.create(tenant=self.actor.tenant, name="PRIVATE BROWSER TAG")
        self.actor.internal_tags.add(secret)
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            SharingDomainAuthority.objects.create(sharing_domain=self.domain, actor_id=self.user.pk,
                approval_reference="SYNTHETIC BROWSER ONLY", code_baseline="a" * 40)

    def test_actual_public_target_on_desktop_and_mobile(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Browser job requires installed Node and Playwright")
        tag = SharedOrganizationTag.objects.select_related("tag").get(organization=self.actor).tag
        self.assertNotEqual(tag.pk, self.sources[1].pk)
        with override_settings(PUBLIC_SITE_ORIGIN=self.live_server_url, PUBLIC_MEDIA_ORIGIN=self.live_server_url):
            result = subprocess.run([
                node, str(Path(settings.BASE_DIR) / "frontend/tests/canonical-public-browser.mjs"),
                self.live_server_url, str(self.actor.pk), str(tag.pk), tag.name, tag.slug,
            ], cwd=settings.BASE_DIR, text=True, capture_output=True, timeout=60)
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-4000:])
        self.assertIn("CANONICAL_PUBLIC_BROWSER_PASS", result.stdout)
