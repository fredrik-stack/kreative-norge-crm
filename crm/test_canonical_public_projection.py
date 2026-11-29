import io
import json
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.core.cache import cache
from django.core.management import call_command
from django.db import connection, transaction, DatabaseError
from django.test import TransactionTestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from crm import test_shared_editorial_tags as fixtures
from crm import test_phase6a2_backfill as threads
from crm.models import (
    EditorialTagAudit, InternalTag, Organization, OrganizationPerson, OrganizationTenantAssignment,
    PersonContact, SharingDomainAuthority, SharedEditorialTag, SharedOrganizationTag,
    Tag, TenantMembership, SharingDomain, SharingAgreement, SharingAgreementAcceptance, Tenant,
)
from crm.test_phase6a1_foundation import fixture_assignment, fixture_bound
from crm.services import canonical_public as projection
from crm.services import shared_editorial_tags as writer
from crm.services.canonical_public_shadow import shadow


@override_settings(SECURE_SSL_REDIRECT=False, CACHES={"default": {
    "BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "canonical-target-tests",
}})
class CanonicalPublicProjectionTests(TransactionTestCase):
    plan = fixtures.EditorialTagTests.plan
    apply = fixtures.EditorialTagTests.apply
    auth = fixtures.EditorialTagTests.auth

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        fixtures.EditorialTagTests.setUp(self)
        self.apply()
        self.auth(published=True)
        from crm.test_cutover_helpers import prepare_synthetic_cutover
        prepare_synthetic_cutover(self.domain)
        Organization.objects.filter(pk=self.org.pk).update(
            name="Public synthetic actor", org_number="998544092", email="official@example.invalid",
        )
        self.org.refresh_from_db()
        self.secret = InternalTag.objects.create(tenant=self.tenants[0], name="PRIVATE CANONICAL TAG")
        self.org.internal_tags.add(self.secret)
        self.scope = {key: self.approval[key] for key in ("domain", "tenants")}
        self.id_path = reverse("public-actors-canonical-detail", kwargs={"canonical_id": self.org.pk})
        self.html_path = reverse("public-actor-detail", kwargs={"actor_id": self.org.pk})

    def mark(self, domain=None, prepare=True):
        if prepare:
            from crm.test_cutover_helpers import prepare_synthetic_cutover
            prepare_synthetic_cutover(domain or self.domain)
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            return SharingDomainAuthority.objects.create(
                sharing_domain=domain or self.domain, actor_id=self.user.pk,
                approval_reference="SYNTHETIC VERIFIED TRANSITION", code_baseline="a" * 40,
            )

    def ready(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT crm_tag_cutover_ready(%s)", [self.domain.pk])
            return cursor.fetchone()[0]

    def test_default_legacy_is_unchanged_and_target_requires_explicit_authority(self):
        before = self.client.get(self.id_path).json()
        self.assertEqual(before["tags"][0]["id"], self.sources[0].pk)
        with override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True):
            self.assertEqual(self.client.get(self.id_path).status_code, 503)
        self.assertEqual(self.client.get(self.id_path).json(), before)
        self.assertEqual(SharingDomainAuthority.objects.count(), 0)

    @override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True)
    def test_one_canonical_identity_common_api_html_search_filter_and_no_private_data(self):
        fixture_assignment(OrganizationTenantAssignment, organization=self.org, tenant=self.tenants[1])
        self.mark()
        row = self.client.get(self.id_path).json()
        target = SharedOrganizationTag.objects.select_related("tag").get(organization=self.org).tag
        self.assertEqual(row["tags"], [{"id": target.pk, "name": target.name, "slug": target.slug}])
        self.assertEqual(row["canonical_id"], self.org.pk)
        self.assertEqual(row["email"], "official@example.invalid")
        for path in ("/api/public/actors/", self.id_path, "/public/actors/", self.html_path):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("PRIVATE", response.content.decode())
            self.assertEqual(response["Cache-Control"], "no-store, max-age=0")
        self.assertEqual(len(self.client.get("/api/public/actors/").json()), 1)
        for query in ({"tag": target.slug}, {"q": target.name}):
            self.assertEqual([r["canonical_id"] for r in self.client.get("/api/public/actors/", query).json()], [self.org.pk])
            self.assertEqual([o.pk for o in self.client.get("/public/actors/", query).context["actors"]], [self.org.pk])
        for query in ({"q": self.secret.name}, {"q": "PRIVATE NOTE"}, {"tag": self.secret.slug}):
            self.assertEqual(self.client.get("/api/public/actors/", query).json(), [])
            self.assertEqual(list(self.client.get("/public/actors/", query).context["actors"]), [])
        for key in ("note", "tenant", "sharing_domain", "assignments", "internal_tags", "canonical_write_stamp"):
            self.assertNotIn(key, row)

    def test_stale_legacy_links_names_new_sources_or_target_drift_cannot_create_authority(self):
        for change in ("remove", "rename", "new", "target"):
            with self.subTest(change=change), transaction.atomic():
                if change == "remove": self.org.tags.clear()
                elif change == "rename": Tag.objects.filter(pk=self.sources[0].pk).update(name="Unapproved semantic change")
                elif change == "new": Tag.objects.create(tenant=self.tenants[0], name="Unclassified new source")
                else: SharedOrganizationTag.objects.filter(organization=self.org).delete()
                self.assertFalse(self.ready())
                with self.assertRaises(DatabaseError), transaction.atomic():
                    SharingDomainAuthority.objects.create(sharing_domain=self.domain, actor_id=self.user.pk, approval_reference="MUST NOT APPLY", code_baseline="a" * 40)
                self.assertEqual(SharingDomainAuthority.objects.count(), 0)
                transaction.set_rollback(True)
        self.assertTrue(self.ready())

    def test_private_workflow_edits_do_not_invalidate_tag_classification_or_get_copied(self):
        InternalTag.objects.filter(pk=self.secret.pk).update(name="PRIVATE CHANGED")
        Organization.objects.filter(pk=self.org.pk).update(note="PRIVATE CHANGED NOTE")
        self.assertTrue(self.ready())
        report = shadow(self.scope, **self.ctx)
        self.assertEqual(report["state"], "SHADOW_MATCH")
        self.assertNotIn("PRIVATE CHANGED", json.dumps(report))
        self.assertEqual(report["writes"], 0)

    @override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True)
    def test_public_contacts_phone_alias_and_unpublished_rules_remain_unchanged(self):
        person = self.people[0]
        PersonContact.objects.create(tenant=person.tenant, person=person, type="EMAIL", value="public@example.invalid", is_public=True)
        PersonContact.objects.create(tenant=person.tenant, person=person, type="EMAIL", value="PRIVATE-CONTACT@example.invalid", is_public=False)
        OrganizationPerson.objects.create(tenant=self.org.tenant, organization=self.org, person=person, publish_person=True)
        hidden = self.people[2]
        hidden.full_name="HIDDEN CONTACT ONLY";hidden.save(update_fields=["full_name"])
        OrganizationPerson.objects.create(tenant=self.org.tenant, organization=self.org, person=hidden, publish_person=True, status="INACTIVE")
        self.mark()
        data = self.client.get(self.id_path).json()
        self.assertEqual(data["people"][0]["public_contacts"], [{"type": "EMAIL", "value": "public@example.invalid"}])
        self.assertEqual(len(data["people"]), 1)
        self.assertIsNone(data["phone"])
        self.assertNotIn("PRIVATE", self.client.get(self.html_path).content.decode())
        alias = "/api/public/actors/998544092/"
        self.assertEqual(self.client.get(alias).json(), data)
        self.assertEqual(self.client.get("/public/actors/998544092/").status_code, 301)
        self.assertEqual(self.client.get(reverse("public-actors-canonical-detail", kwargs={"canonical_id": self.orgs[1].pk})).status_code, 404)
        self.assertEqual(self.client.get("/api/public/actors/", {"q": hidden.full_name}).json(), [])

    def test_marker_and_flag_rollback_never_reopen_legacy_and_direct_reader_is_closed(self):
        self.mark()
        for path in (self.id_path, self.html_path): self.assertEqual(self.client.get(path).status_code, 503)
        with self.assertRaises(projection.PublicProjectionUnavailable):
            from crm.services.public_actor_identity import public_actors
            list(public_actors())
        with override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED="true"):
            self.assertEqual(self.client.get(self.id_path).status_code, 503)

    @override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True, SHARING_ACCESS_ENABLED=True,
                       SHARED_EDITORIAL_TAGS_ENABLED=True, STRICT_TENANT_ACCESS_ENABLED=True)
    def test_authorized_tag_update_is_live_without_replaying_frozen_legacy(self):
        self.mark()
        before = writer.read_profile_tags(**self.context)
        writer.write_profile_tags(expected_revision=before["revision"], operation_id=str(uuid.uuid4()), shared_ids=[],
                                  internal_names=[t["name"] for t in before["internal"]], **self.context)
        self.assertEqual(self.client.get(self.id_path).json()["tags"], [])
        self.assertEqual(self.org.tags.count(), 1)
        self.assertNotContains(self.client.get(self.html_path), before['shared'][0]['name'])
        self.assertEqual(self.client.get("/api/public/actors/", {"tag": self.sources[0].slug}).json(), [])

    @override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True)
    def test_public_queries_do_not_fetch_legacy_notes_or_internal_tag_tables(self):
        self.mark()
        with CaptureQueriesContext(connection) as queries:
            self.assertEqual(self.client.get(self.id_path).status_code, 200)
        for query in queries:
            sql = query["sql"]
            self.assertNotIn('"crm_organization"."note"', sql)
            self.assertNotIn("crm_internaltag", sql)
            self.assertNotIn("crm_organizationnoteoverlay", sql)

    @override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True)
    def test_target_is_read_only_and_rejects_missing_published_assignment(self):
        published=fixture_bound(Organization,tenant=self.tenants[0],sharing_domain=self.domain,name='Unassigned published synthetic',note=None,is_published=True)
        before = list(Organization.objects.values())
        with self.assertRaises(DatabaseError):self.mark(prepare=False)
        self.assertEqual(self.client.get("/api/public/actors/").status_code, 503)
        self.assertEqual(list(Organization.objects.values()), before)
        self.assertEqual(EditorialTagAudit.objects.count(), 0)

    def test_shadow_has_private_no_clobber_manifest_and_sanitized_stdout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            root.chmod(0o700)
            scope = root / "scope.json";scope.write_text(json.dumps(self.scope))
            dest = root / "shadow.json";out = io.StringIO()
            options = {key: value for key, value in self.ctx.items()}
            call_command("shadow_canonical_public", scope_path=str(scope), manifest_path=str(dest), stdout=out, **options)
            report = json.loads(out.getvalue())
            self.assertEqual(report["state"], "SHADOW_MATCH")
            self.assertFalse(report["summary"]["activation_allowed"])
            self.assertNotIn("digest", out.getvalue());self.assertNotIn("source_id", out.getvalue())
            self.assertEqual(dest.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(dest.read_text())["writes"], 0)
            with self.assertRaises(Exception):
                call_command("shadow_canonical_public", scope_path=str(scope), manifest_path=str(dest), stdout=io.StringIO(), **options)

    @override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True)
    def test_ambiguous_alias_across_domains_remains_404_without_merging_identities(self):
        domain=SharingDomain.objects.create(name="Second synthetic domain",slug="second-public-domain")
        tenant=fixture_bound(Tenant,name="Second tenant",slug="second-public",sharing_domain=domain)
        duplicate=fixture_bound(Organization,tenant=tenant,sharing_domain=domain,name="Other public actor",org_number=self.org.org_number,is_published=True)
        fixture_assignment(OrganizationTenantAssignment,organization=duplicate,tenant=tenant)
        TenantMembership.objects.create(user=self.user,tenant=tenant,role="redigerer")
        agreement=SharingAgreement.objects.create(sharing_domain=domain,version=1,text="SYNTHETIC ONLY",effective_at=timezone.now()-timedelta(days=1),created_by=self.user)
        SharingAgreementAcceptance.objects.create(user=self.user,tenant=tenant,agreement=agreement)
        self.mark(domain);self.mark()
        for path in ("/api/public/actors/998544092/","/public/actors/998544092/"):
            response=self.client.get(path);self.assertEqual(response.status_code,404);self.assertNotIn("Location",response)
            self.assertNotIn("Other public actor",response.content.decode())
        self.assertEqual({r["canonical_id"] for r in self.client.get("/api/public/actors/").json()},{self.org.pk,duplicate.pk})
        self.assertEqual(self.client.get(self.id_path).status_code,200)
        self.assertEqual(self.client.get(reverse("public-actors-canonical-detail",kwargs={"canonical_id":duplicate.pk})).status_code,200)

    @override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True)
    def test_tag_projection_queries_are_batched_independent_of_card_count(self):
        for org in self.orgs[1:16]:
            Organization.objects.filter(pk=org.pk).update(is_published=True)
            if not OrganizationTenantAssignment.objects.filter(organization=org,tenant=org.tenant).exists():
                fixture_assignment(OrganizationTenantAssignment,organization=org,tenant=org.tenant)
        self.mark()
        for params,expected in (({"q":"Public synthetic actor"},1),({},16)):
            with CaptureQueriesContext(connection) as queries:
                response=self.client.get("/api/public/actors/",params)
            self.assertEqual(response.status_code,200);self.assertEqual(len(response.json()),expected)
            tag_queries=[q for q in queries if "crm_sharedorganizationtag" in q["sql"]]
            self.assertGreaterEqual(len(tag_queries),1);self.assertLessEqual(len(tag_queries),2)

    @override_settings(CANONICAL_PUBLIC_PROJECTION_ENABLED=True, SHARING_ACCESS_ENABLED=True,
                       SHARED_EDITORIAL_TAGS_ENABLED=True, STRICT_TENANT_ACCESS_ENABLED=True)
    def test_target_read_uses_one_snapshot_while_authorized_tag_write_commits(self):
        self.mark();before=writer.read_profile_tags(**self.context);original=projection._validate_target
        def write():
            writer.write_profile_tags(expected_revision=before["revision"],operation_id=str(uuid.uuid4()),shared_ids=[],
                internal_names=[t["name"] for t in before["internal"]],**self.context)
        def after_snapshot():
            original()
            thread,errors=threads.LegacyBackfillTests.thread(self,write);thread.join(10)
            self.assertFalse(thread.is_alive());self.assertEqual(errors,[])
        with patch.object(projection,"_validate_target",side_effect=after_snapshot):
            response=self.client.get(self.id_path)
        self.assertEqual(response.status_code,200);self.assertTrue(response.json()["tags"])
        self.assertEqual(self.client.get(self.id_path).json()["tags"],[])

    def test_stale_shadow_reports_unclassified_sources_and_never_repairs_links(self):
        self.org.tags.clear();Tag.objects.create(tenant=self.tenants[0],name="Unclassified new source")
        report=shadow(self.scope,**self.ctx)
        self.assertEqual(report["state"],"BLOCKED");self.assertEqual(report["writes"],0)
        self.assertEqual(report["plan"]["summary"]["unclassified_sources"],1)
        self.assertEqual(report["plan"]["summary"]["approved_sources"],62)
        self.assertEqual(self.org.tags.count(),0)
        self.assertEqual(SharedOrganizationTag.objects.filter(organization=self.org).count(),1)

    def test_authority_rechecks_tag_state_after_waiting_for_legacy_commit(self):
        with transaction.atomic():
            self.org.tags.clear()
            thread,errors=threads.LegacyBackfillTests.thread(self,self.mark)
            threads.LegacyBackfillTests._wait_for_lock_waiter(self)
        thread.join(8)
        self.assertFalse(thread.is_alive());self.assertEqual(len(errors),1)
        self.assertIsInstance(errors[0],DatabaseError)
        self.assertEqual(SharingDomainAuthority.objects.count(),0)
