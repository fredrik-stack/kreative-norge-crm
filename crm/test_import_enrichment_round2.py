"""Synthetic sources only. No real provider transport or profile writes."""
from pathlib import Path
from unittest.mock import Mock, patch
from uuid import uuid4

from django.test import TransactionTestCase, override_settings

from crm import test_import_field_mapping as mapping, test_import_sheets as sheets, test_import_v2_start as fixture
from crm.models import ImportImageRenewal, ImportRegistrySearch, ImportSiteSearch
from crm.services import editor_brreg
from crm.services.import_v2 import (
    analysis, image_discovery, image_preparation, image_renewal,
    registry_search, review, schema, site_search, transient_image,
)


@override_settings(
    **fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
    IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMAGE_ASSET_FEATURE_ENABLED=True,
    IMPORT_V2_DASHBOARD_ENABLED=True, IMPORT_V2_REVIEW_ENABLED=True, IMPORT_GOOGLE_CLIENT_ID=sheets.CLIENT,
    IMPORT_V2_SITE_SEARCH_ENABLED=True, PUBLIC_SITE_ORIGIN="https://staging.northernsound.no",
    BRAVE_IMAGE_SEARCH_API_KEY="fixture-only", IMPORT_V2_IMAGE_NETWORK_ENABLED=True,
    IMPORT_V2_ENRICHMENT_FETCH_ENABLED=True,
)
class ReviewSuggestionTests(TransactionTestCase):
    create = fixture.ImportStartTests.create
    command = fixture.ImportStartTests.command

    def setUp(self):
        # These transport tests simulate an independently cleared synthetic business.
        from unittest.mock import patch as mock_patch
        self.enterContext(mock_patch("crm.services.import_v2.research_clearance._independent", return_value=True))
        self.setup_transport()

    def setup_transport(self):
        fixture.ImportStartTests.setUp(self)
        self.choices["enrichment"] = "EXTENDED"
        self.enterContext(override_settings(BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk))
        self.enterContext(patch.object(transient_image, "root", return_value=Path(self.tmp.name)))
        self.registry = self.enterContext(patch.object(editor_brreg, "lookup", side_effect=AssertionError("register")))
        self.images = self.enterContext(patch.object(image_renewal, "_transport", side_effect=AssertionError("image")))
        self.web = Mock(side_effect=AssertionError("web"))

    def start(self, state, runner):
        scope = self.ctx | {"job_id":state["id"]}
        analysis.start(**scope, expected_revision=state["revision"], operation_id=uuid4())
        while analysis.run_one(provider_runner=runner):
            pass
        return dict(scope, revision=state["revision"], ordinal=0)

    def assert_no_search(self, scope):
        detail = review.detail(**scope)
        self.assertIsNone(detail["brreg_search"])
        self.assertIsNone(detail["site_search"])
        common = scope | {"expected_revision":0, "public_name":"Syntetisk Deltaker"}
        with self.assertRaises(review.ReviewError):
            site_search.search(**common, transport=self.web)
        with self.assertRaises(review.ReviewError):
            registry_search.search(**common)
        with self.assertRaises(image_preparation.ImagePreparationError):
            image_renewal.renew(**scope, operation_id=uuid4(), organization_id=None, query="Syntetisk Deltaker")
        self.assertFalse(ImportSiteSearch.objects.exists() or ImportRegistrySearch.objects.exists()
                         or ImportImageRenewal.objects.exists())
        for service in (self.registry, self.images, self.web):
            service.assert_not_called()

    def test_person_only_package_excel_csv_sheet_and_legacy_delayed_task(self):
        name = "Syntetisk Deltaker"
        headers = ["Navn", "E-post", "Telefon"]
        row = [name, "private@example.org", "+12025550155"]
        calls = Mock(side_effect=AssertionError("personal data in outgoing request"))
        package = self.create({"PERSONER":[dict(person_source_id="p", full_name=name, tenant_note="Private") ]})
        self.assert_no_search(self.start(package, calls))
        with patch.object(schema, "SHEETS", {"Liste":headers}), patch.object(schema,"VERSION",""):
            excel = fixture.package({"Liste":[dict(zip(headers,row))]})
        for kind, sheet, content in [
            ("XLSX", "Liste", excel),
            ("CSV", "CSV", (";".join(headers)+"\n"+";".join(row)+"\n").encode()),
            ("GOOGLE_SHEET", "Valgt fane", sheets.copy(("Valgt fane", [headers,row]))),
        ]:
            with self.subTest(kind=kind):
                state = self.create(format=kind, branch="CUSTOM", content=content)
                state = self.command(state, {"kind":"MAPPING", "mapping":{sheet:mapping.participants()}})
                self.assert_no_search(self.start(state, calls))
                legacy = self.create(format=kind, branch="CUSTOM", content=content)
                legacy = self.command(legacy, {"kind":"MAPPING","mapping":{sheet:{
                    "entities":{"AKTØRER":{"name":"Navn","email":"E-post","phone":"Telefon"}},
                }}})
                # A paused, previously scheduled operation must recheck the saved
                # tab and header before dispatch, including on the next day.
                with patch.object(image_discovery, "plan", return_value=("PLANNED", {
                    "brave_available":True, "brave_name_checked":True,
                })):
                    scope = self.start(legacy, calls)
                self.assert_no_search(scope)
                saved = image_preparation.current(**scope, organization_id=None)
                self.assertEqual(saved["suggestions"]["status"], "DISABLED")
                self.assertIsNone(saved["expires_in_ms"])
                self.assertIsNone(saved["keep_preview_url"])
        calls.assert_not_called()

    def test_mixed_sheet_only_the_public_actor_name_can_leave(self):
        name = "Syntetisk Deltaker"
        public = "Prøvearena"
        table = [["Aktørnavn","Personnavn","Epost","Telefon"], [public,name,"private@example.org","+12025550155"]]
        state = self.create(format="GOOGLE_SHEET", branch="CUSTOM", content=sheets.copy(("Liste",table)))
        state = self.command(state, {"kind":"MAPPING","mapping":{"Liste":{
            "profile_type":"mixed",
            "entities":{"PERSONER":{"full_name":"Personnavn"},"AKTØRER":{"name":"Aktørnavn"}},
            "contacts":[{"column":"Telefon","kind":"PHONE","owners":"person"},
                        {"column":"Epost","kind":"EMAIL","owners":"person"}],
        }}})
        calls = Mock(return_value=("NO_RESULT", []))
        scope = self.start(state, calls)
        calls.assert_called_once()
        self.assertEqual(calls.call_args.args, ("BRAVE",))
        self.assertEqual(calls.call_args.kwargs["argument"]["name"], public)
        for private in table[1][1:]:
            self.assertNotIn(private, str(calls.call_args))
        self.assert_no_search(scope | {"ordinal":1})
        detail = review.detail(**scope)
        self.assertEqual(detail["enrichment_status"], "NO_BASIS")
        self.assertEqual(detail["brreg_search"]["status"], "AVAILABLE")
        self.assertEqual(detail["site_search"]["status"], "AVAILABLE")
        for private in table[1][1:] + ["Synthetic import"]:
            with self.assertRaises(image_preparation.ImagePreparationError):
                image_renewal.renew(**scope, organization_id=None, operation_id=uuid4(), query=private)
        self.images.assert_not_called()
        self.assertFalse(ImportImageRenewal.objects.exists())

    def test_manual_selection_cannot_inherit_no_match_eligibility(self):
        scope = self.start(self.create(), Mock(return_value=("NO_RESULT", [])))
        self.assertEqual(review.detail(**scope)["site_search"]["status"], "AVAILABLE")
        with patch.object(review, "_latest", return_value=Mock(
            status="OPEN", revision=1, decisions={"identity":{"mode":"EXISTING","target_id":999}},
        )):
            for lookup, extras in [(site_search.search, {"transport":self.web}), (registry_search.search, {})]:
                with self.assertRaises(review.ReviewError):
                    lookup(**scope, **extras, public_name="Synthetic actor", expected_revision=1)
        self.web.assert_not_called()
        self.registry.assert_not_called()

    def website_scope(self, website="https://arena.example.org/arrangement", level="EXTENDED"):
        self.choices["enrichment"]=level
        return self.start(self.create({"AKTØRER":[dict(actor_source_id="a", name="Visningsscene",website=website)]}),
                          Mock(return_value=("NO_RESULT", [])))

    def test_confirmed_pages_have_fixed_limits_and_selected_fields_only(self):
        from django.db import connection
        from rest_framework.test import APIClient
        from crm.models import ImportOfficialLookup
        from crm.services.images.fetch import SecureFetchResult
        from crm.services.import_v2 import enrichment

        api=APIClient()
        api.force_authenticate(self.user)
        pages=[]
        def fetch(url,**kwargs):
            self.assertFalse(connection.in_atomic_block)
            self.assertIn(enrichment.OFFICIAL,analysis._reserved_providers(analysis.clock()))
            self.assertTrue(callable(kwargs.pop("connection_factory")))
            self.assertEqual(kwargs,dict(expected="html",max_bytes=1_000_000,max_redirects=1,canonical_site_only=True))
            pages.append(url)
            html=(b'<meta name="description" content="Offentlig beskrivelse"/>'
                  b'<a href="/om">Om</a><a href="/kontakt">Kontakt</a><a href="/musikk">Musikk</a>'
                  b'<a href="https://other.example.org/om">Ignored</a>'
                  b'<a href="https://instagram.com/arena/?ref=token">Instagram</a>'
                  b'<a href="https://open.spotify.com/artist/example">Music</a><p>private@example.org</p>')
            return SecureFetchResult(url,url,"text/html",html if url.endswith("/") else b"<p>Nothing</p>",0)

        for level,count in [("TARGETED",2),("EXTENDED",4)]:
            scope=self.website_scope(level=level)
            slot=review.detail(**scope)["official_site"]
            self.assertEqual(slot["status"],"AVAILABLE")
            route=f"/api/tenants/{self.tenant.pk}/import-v2/jobs/{scope['job_id']}/review/0/official-site/"
            body=dict(revision=scope["revision"],expected_revision=0,website=slot["website"],confirmed=True)
            pages.clear()
            with patch("crm.services.images.fetch.fetch_external_resource",side_effect=fetch):
                for changes in [dict(confirmed=False),dict(confirmed=1),dict(website="https://other.example.org/")]:
                    self.assertEqual(api.post(route,body | changes, format="json").status_code,403)
                self.assertEqual(pages,[])
                response=api.post(route,body,format="json")
                self.assertEqual(response.status_code,200,response.data)
                self.assertIn("no-store",response["Cache-Control"])
                self.assertEqual(response.data["status"],"FOUND")
                self.assertEqual(response.data["remaining"],0)
                self.assertEqual(api.post(route,body,format="json").data,response.data)
                self.assertEqual(review.detail(**scope)["official_site"],response.data)
                self.assertEqual(pages,["https://arena.example.org/"+path for path in ("","om","kontakt","musikk")[:count]])
            offer,=response.data["sources"]
            self.assertEqual(offer["fields"],dict(description="Offentlig beskrivelse",
                instagram_url="https://instagram.com/arena/"))
            self.assertEqual(offer["music"],["https://open.spotify.com/artist/example"])
            self.assertNotIn("private@",str(ImportOfficialLookup.objects.values().all()))
            self.assertEqual(review.detail(**scope)["review"]["revision"],0)
            command={"type":"OFFICIAL_SOURCE","source_id":offer["id"],"field":"instagram_url"}
            saved=review.save(**scope,expected_revision=0,operation_id=uuid4(),command=command)
            selected=saved["review"]["decisions"]["fields"]
            self.assertEqual(set(selected),{"instagram_url"})
            self.assertEqual(selected["instagram_url"]["value"],offer["fields"]["instagram_url"])
            self.assertEqual(selected["instagram_url"]["official_id"],offer["id"])
            self.assertEqual(review.detail(**scope)["review"]["decisions"]["fields"],selected)
            with self.assertRaises(review.ReviewError):
                review.save(**scope,expected_revision=1,operation_id=uuid4(),command=command | {"field":"music"})

    def test_only_selected_published_crm_website_can_supply_missing_input(self):
        from crm.models import Organization, OrganizationTenantAssignment
        from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
        from crm.services.import_v2 import official_site
        website="https://crm.example.org/"
        actor=fixture_bound(Organization,tenant=self.tenant,sharing_domain=self.tenant.sharing_domain,
                            name="Synthetic actor",website_url=website,is_published=True)
        fixture_assignment(OrganizationTenantAssignment,organization=actor,tenant=self.tenant)
        scope=self.start(self.create(),Mock(return_value=("NO_RESULT",[])))
        detail=review.detail(**scope)
        self.assertIsNone(detail["official_site"])
        target=detail["matches"][0]
        chosen=review.save(**scope,command=dict(type="IDENTITY",mode="EXISTING",target_id=actor.pk,
            target_stamp=target["stamp"]),expected_revision=0,operation_id=uuid4())
        self.assertEqual(chosen["official_site"]["website"],website)
        actor.is_published=False
        actor.save(update_fields=["is_published"])
        with patch.object(official_site,"_read") as transport:
            with self.assertRaises(review.ReviewError):
                official_site.lookup(**scope,expected_revision=1,website=website,confirmed=True)
            transport.assert_not_called()

    def test_unsafe_website_person_disabled_and_wrong_owner_do_not_consume_a_page(self):
        from crm.models import ImportOfficialLookup
        from crm.services.import_v2 import official_site
        with patch.object(official_site,"_read") as transport:
            for website in ["https://127.0.0.1/", "https://user:secret@example.org/",
                            "https://www.instagram.com/profile/", "https://example.org/?token=example",
                            "http://example.org/"]:
                scope=self.website_scope(website)
                self.assertIsNone(review.detail(**scope)["official_site"])
                with self.assertRaises(review.ReviewError):
                    official_site.lookup(**scope,website=website,expected_revision=0,confirmed=True)
            self.assertIsNone(review.detail(**self.website_scope(level="NONE"))["official_site"])
            scope=self.website_scope()
            for flags in [dict(BRAVE_IMAGE_SEARCH_USER_ID=self.user.pk+1),
                          dict(IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False),dict(PUBLIC_SITE_ORIGIN="https://other.example.org")]:
                with self.settings(**flags):
                    self.assertIsNone(review.detail(**scope)["official_site"])
                    with self.assertRaises(review.ReviewError):
                        official_site.lookup(**scope,website="https://arena.example.org/arrangement",expected_revision=0,confirmed=True)
            transport.assert_not_called()
            self.assertFalse(ImportOfficialLookup.objects.exists())

    def test_stale_response_discards_the_payload_and_a_lost_response_spends_one_page(self):
        from crm.models import ImportOfficialLookup
        from crm.services.import_v2 import enrichment,official_site
        scope=self.website_scope()
        command=dict(website="https://arena.example.org/arrangement",expected_revision=0,confirmed=True)
        def change(url, **kwargs):
            review.save(**scope,operation_id=uuid4(),expected_revision=0,command={
                "type":"FIELD","field":"description","mode":"VALUE","value":"Manuelt rettet"})
            return "FOUND",{"source":{"url":url},"values":{"description":"Gammelt forslag"}}
        with patch.object(enrichment,"official_lookup",side_effect=change):
            with self.assertRaisesMessage(review.ReviewError,"STALE_REVISION"):
                official_site.lookup(**scope,**command)
        self.assertEqual(ImportOfficialLookup.objects.get().proposal,{})
        self.assertEqual(review.detail(**scope)["review"]["decisions"]["fields"]["description"]["value"],"Manuelt rettet")
        second=self.website_scope()
        with patch.object(enrichment,"official_lookup",side_effect=TimeoutError) as lookup:
            for _ in range(2):
                result=official_site.lookup(**second,**command)
                self.assertEqual((result["status"],result["remaining"]),("FAILED",3))
            lookup.assert_called_once()

    def test_new_unselected_match_after_analysis_blocks_previously_available_search(self):
        from crm.models import Organization, OrganizationTenantAssignment
        from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
        from crm.services.import_v2 import official_site
        scope=self.website_scope()
        self.assertEqual(review.detail(**scope)["official_site"]["status"], "AVAILABLE")
        actor=fixture_bound(Organization,tenant=self.tenant,sharing_domain=self.tenant.sharing_domain,
                            name="Visningsscene",is_published=True)
        fixture_assignment(OrganizationTenantAssignment,organization=actor,tenant=self.tenant)
        after=review.detail(**scope)
        for field in ("site_search","brreg_search","official_site"):
            self.assertIsNone(after[field])
        with patch.object(official_site,"_read") as transport:
            with self.assertRaises(review.ReviewError):
                official_site.lookup(**scope,expected_revision=0,website="https://arena.example.org/arrangement",confirmed=True)
            transport.assert_not_called()

    def test_simultaneous_tabs_and_same_page_replay_share_one_reservation(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from django.db import close_old_connections
        from crm.models import ImportOfficialLookup
        from crm.services.import_v2 import enrichment,official_site
        scope=self.website_scope()
        started,finish=Event(),Event()
        command=dict(scope,website="https://arena.example.org/arrangement",expected_revision=0,confirmed=True)
        def block(url, **kwargs):
            started.set()
            finish.wait(8)
            return "NO_RESULT",{"source":{"url":url},"values":{}}
        def first():
            try:
                return official_site.lookup(**command)
            finally:
                close_old_connections()
        with patch.object(enrichment,"official_lookup",side_effect=block) as transport, ThreadPoolExecutor(1) as pool:
            first_tab=pool.submit(first)
            try:
                self.assertTrue(started.wait(6))
                self.assertEqual(official_site.lookup(**command)["status"],"BUSY")
            finally:
                finish.set()
            self.assertEqual(first_tab.result()["status"],"NO_RESULT")
            self.assertEqual(official_site.lookup(**command)["status"],"NO_RESULT")
            transport.assert_called_once()
        self.assertEqual(ImportOfficialLookup.objects.count(),1)

    @override_settings(BRAVE_SHARED_BUDGET_ENABLED=True)
    def test_group_page_requires_confirmed_identity_and_published_crm_site(self):
        from crm.models import Organization, OrganizationTenantAssignment, ImportSearchAttempt
        from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
        from crm.services.import_v2 import enrichment, official_site, search_selection
        website="https://approved.example.org/"
        actor=fixture_bound(Organization,tenant=self.tenant,sharing_domain=self.tenant.sharing_domain,
                            name="Scenegalleriet",website_url=website,is_published=True)
        fixture_assignment(OrganizationTenantAssignment,organization=actor,tenant=self.tenant)
        state=self.create({"AKTØRER":[dict(actor_source_id="a",name="Scenegalleriet"),
                            dict(actor_source_id="b",name="Filadressen",website="https://manual.example.org/"),
                            dict(actor_source_id="c",name="Avvalgt arena",website="https://skip.example.org/")]})
        scope=self.ctx | {"job_id":state["id"]}
        preview=search_selection.preview(**scope)
        self.assertEqual([item["ordinal"] for item in preview["rows"]],[0,1,2])
        analysis.start(**scope,expected_revision=state["revision"],operation_id=uuid4(),
                       selection=dict(basis=preview["basis"],ordinals=[0,1]))
        while analysis.run_one(provider_runner=Mock(return_value=("NO_RESULT",[]))):
            pass
        scope["revision"]=state["revision"]
        with patch.object(enrichment,"official_lookup",return_value=("FOUND",{
            "source":{"url":website},"values":{"social_links":["https://www.facebook.com/scene/"]},
        })) as transport:
            with self.assertRaises(review.ReviewError):
                search_selection.dispatch(**scope,ordinal=2,purpose="PAGE",expected_revision=0)
            with self.assertRaises(review.ReviewError):
                search_selection.dispatch(**scope,ordinal=0,purpose="PAGE",expected_revision=0)
            manual=review.detail(**scope,ordinal=1)["official_site"]
            self.assertFalse(manual["automatic"])
            self.assertEqual(search_selection.dispatch(**scope,ordinal=1,purpose="PAGE",expected_revision=0)["status"],
                             "NOT_PLANNED")
            transport.assert_not_called()
            target=review.detail(**scope,ordinal=0)["matches"][0]
            chosen=review.save(**scope,ordinal=0,expected_revision=0,operation_id=uuid4(),command={
                "type":"IDENTITY","mode":"EXISTING","target_id":actor.pk,"target_stamp":target["stamp"]})
            self.assertTrue(chosen["official_site"]["automatic"])
            response=search_selection.dispatch(**scope,ordinal=0,purpose="PAGE",expected_revision=1)
            self.assertEqual(response["status"],"FOUND")
            self.assertEqual(response["sources"][0]["fields"],{"facebook_url":"https://www.facebook.com/scene/"})
            self.assertEqual(review.detail(**scope,ordinal=0)["official_site"],response)
            search_selection.dispatch(**scope,ordinal=0,purpose="PAGE",expected_revision=1)
            transport.assert_called_once_with(website, fetch=official_site._fetch_page)
            self.assertEqual(ImportSearchAttempt.objects.get(purpose="PAGE").offered,1)

    def test_slow_page_and_redirect_share_one_deadline(self):
        from crm.services.images import fetch
        from crm.services.import_v2 import official_site
        url = "https://arena.example.org/"

        def read(url, *, connection_factory, **kwargs):
            connection_factory("https", "arena.example.org", 443, "192.0.2.1", 10, 10)
            connection_factory("https", "www.arena.example.org", 443, "192.0.2.2", 10, 10)
            return fetch.SecureFetchResult(url, url, "text/html", b"<html/>", 1)

        with patch.object(fetch, "fetch_external_resource", side_effect=read), \
                patch.object(fetch, "_default_connection_factory") as connect, \
                patch.object(official_site, "monotonic", side_effect=[20, 21, 24, 26]):
            self.assertEqual(official_site._read(url), ("FAILED", {}, []))
            self.assertEqual([call.args[-2:] for call in connect.call_args_list], [(4, 4), (1, 1)])

    def test_worker_error_without_source_url_cannot_repeat_same_root(self):
        from crm.models import Organization, OrganizationTenantAssignment
        from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
        from crm.services.import_v2 import enrichment, official_site
        website = "https://arena.example.org/"
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.tenant.sharing_domain,
                              name="Visningsscene", website_url=website, is_published=True)
        fixture_assignment(OrganizationTenantAssignment, organization=actor, tenant=self.tenant)
        state = self.create({"AKTØRER": [dict(actor_source_id="a", name=actor.name, website=website)]})

        def runner(provider, **kwargs):
            if provider == enrichment.OFFICIAL and kwargs["slot"] == 2:
                return "PROVIDER_ERROR", {"code": "TIMEOUT"}
            return "NO_RESULT", []

        scope = self.start(state, runner)
        target = review.detail(**scope)["matches"][0]
        chosen = review.save(**scope, expected_revision=0, operation_id=uuid4(), command={
            "type":"IDENTITY", "mode":"EXISTING", "target_id":actor.pk, "target_stamp":target["stamp"]})
        self.assertEqual(chosen["official_site"]["remaining"], 3)
        with patch.object(official_site, "_read") as transport:
            result = official_site.lookup(**scope, website=website, confirmed=True, expected_revision=1)
            self.assertEqual(result["status"], "USED")
            transport.assert_not_called()

    def actor(self, name, **fields):
        from crm.models import Organization, OrganizationTenantAssignment
        from crm.test_phase6a1_foundation import fixture_bound, fixture_assignment
        actor = fixture_bound(Organization, tenant=self.tenant, sharing_domain=self.tenant.sharing_domain,
                              name=name, **fields)
        fixture_assignment(OrganizationTenantAssignment, organization=actor, tenant=self.tenant)
        return actor

    def save_choice(self, scope, rev, **command):
        return review.save(**scope, expected_revision=rev, operation_id=uuid4(), command=command)

    def test_official_proposal_must_still_match_website_when_approving(self):
        from crm.services.import_v2 import official_site
        original = "https://current.example.org/"
        chosen = "https://chosen.example.org/"
        actor = self.actor("Synthetic actor", website_url=original, is_published=True)
        scope = self.start(self.create(), Mock(return_value=("NO_RESULT", [])))
        target = review.detail(**scope)["matches"][0]
        detail = self.save_choice(scope, 0, type="IDENTITY", mode="EXISTING", target_id=actor.pk,
                                  target_stamp=target["stamp"])
        stamps = detail["crm_field_stamps"]
        self.save_choice(scope, 1, type="FIELD", field="website", mode="VALUE", value=chosen,
                         expected_stamp=stamps["website"])
        with patch.object(official_site, "_read", return_value=(
                "FOUND", dict(url=chosen, fields={"description": "Beskrivelse A"}, music=[]), [])) as transport:
            source, = official_site.lookup(**scope, expected_revision=2, website=chosen, confirmed=True)["sources"]
            selected = self.save_choice(scope, 2, type="OFFICIAL_SOURCE", field="description",
                                        source_id=source["id"], expected_stamp=stamps["description"])
            self.assertNotIn("REVIEW_SOURCE_STALE", [p["code"] for p in selected["review"]["problems"]])
            for rev, edit in enumerate([dict(mode="VALUE",value="https://b.example.org/"),
                                        dict(mode="KEEP",index=None)], 3):
                result = self.save_choice(scope, rev, type="FIELD", field="website",
                                          expected_stamp=stamps["website"], **edit)
                self.assertIn("REVIEW_SOURCE_STALE", [p["code"] for p in result["review"]["problems"]])
                with self.assertRaises(review.ReviewBlocked) as blocked:
                    self.save_choice(scope, rev+1, type="APPROVE")
                self.assertIn("REVIEW_SOURCE_STALE", [p["code"] for p in blocked.exception.problems])
            fixed = self.save_choice(scope, 5, type="FIELD", field="description", mode="KEEP", index=None,
                                     expected_stamp=stamps["description"])
            self.assertNotIn("REVIEW_SOURCE_STALE", [p["code"] for p in fixed["review"]["problems"]])
            transport.assert_called_once()

    def deferred_scope(self, name, **fields):
        from crm.services.import_v2 import search_selection
        state = self.create({"AKTØRER":[dict(actor_source_id="a", name=name, **fields)]})
        scope = dict(self.ctx, job_id=state["id"])
        preview = search_selection.preview(**scope)
        analysis.start(**scope, expected_revision=state["revision"], operation_id=uuid4(),
                       selection=dict(basis=preview["basis"], ordinals=[0]))
        while analysis.run_one(provider_runner=Mock(return_value=("NO_RESULT", {}))):
            pass
        return dict(scope, revision=state["revision"], ordinal=0)

    @override_settings(BRAVE_SHARED_BUDGET_ENABLED=True)
    def test_deferred_image_stops_after_edit_or_change_of_identity(self):
        from crm.services.import_v2 import search_selection, live_matches
        for field, value in [("website","https://changed.example.org/"), ("org_number","123456785")]:
            scope = self.deferred_scope("Arenateltet")
            self.save_choice(scope, 0, type="FIELD", field=field, mode="VALUE", value=value)
            self.assertEqual(search_selection.dispatch(**scope, expected_revision=1, purpose="IMAGE")["status"],
                             "NOT_PLANNED")
        url = "https://previous.example.org/"
        self.actor("Sommerfestivalen", is_published=True, website_url=url)
        self.actor("Annet arrangement", is_published=True)
        scope = self.deferred_scope("Sommerfestivalen", website=url)
        target, = live_matches.search(**scope, expected_revision=0, query="Annet arrangement")["matches"]
        self.save_choice(scope, 0, type="IDENTITY", mode="EXISTING", target_id=target["id"],
                         target_stamp=target["stamp"])
        self.assertEqual(search_selection.dispatch(**scope, expected_revision=1, purpose="IMAGE")["status"],
                         "NOT_PLANNED")
        self.save_choice(scope, 1, type="IDENTITY", mode="CREATE", target_id=None, target_stamp=None)
        self.assertEqual(search_selection.dispatch(**scope, expected_revision=2, purpose="IMAGE")["status"],
                         "NOT_PLANNED")
        self.images.assert_not_called()
        self.assertFalse(ImportImageRenewal.objects.exists())

    def test_approved_proposal_is_rechecked_in_the_completion_plan(self):
        from crm.models import ImportOfficialLookup
        from crm.services.import_v2 import completion, official_site
        url = "https://arena.example.org/"
        scope = self.website_scope(website=url)
        job = {key: value for key, value in scope.items() if key != "ordinal"}
        with patch.object(official_site, "_read", return_value=(
                "FOUND", dict(url=url, fields={"description": "Beskrivelse A"}, music=[]), [])):
            source, = official_site.lookup(**scope, expected_revision=0, website=url, confirmed=True)["sources"]
        self.save_choice(scope, 0, type="OFFICIAL_SOURCE", field="description", source_id=source["id"])
        self.save_choice(scope, 1, type="APPROVE")
        self.assertIsNotNone(completion.plan(**job)["version"])
        # Simulate an earlier, already approved review pointing at a different source.
        ImportOfficialLookup.objects.filter(pk=source["id"]).update(context_key="0"*64)
        self.assertIsNone(completion.plan(**job)["version"])

    @override_settings(BRAVE_SHARED_BUDGET_ENABLED=True)
    def test_image_without_home_or_publication_skips_only_image(self):
        from crm.services.import_v2 import search_selection
        for visible, name in [(True,"Publisert arena"), (False,"Lukket arena")]:
            actor = self.actor(name, is_published=visible)
            scope = self.deferred_scope(name)
            target, = review.detail(**scope)["matches"]
            self.save_choice(scope, 0, type="IDENTITY", mode="EXISTING", target_id=actor.pk,
                             target_stamp=target["stamp"])
            self.assertEqual(search_selection.dispatch(**scope, expected_revision=1, purpose="IMAGE")["status"],
                             "NOT_PLANNED")
            if visible:
                with patch.object(editor_brreg, "lookup", return_value=[]) as registry:
                    self.assertEqual(search_selection.dispatch(**scope, expected_revision=1, purpose="REGISTRY")["status"],
                                     "EMPTY")
                    registry.assert_called_once()
        self.images.assert_not_called()
        self.assertFalse(ImportImageRenewal.objects.exists())

    @override_settings(BRAVE_SHARED_BUDGET_ENABLED=True)
    def test_revision_changed_between_dispatch_and_image_reservation_has_no_transport(self):
        from crm.services.import_v2 import search_selection
        scope = self.deferred_scope("Konsertarena")
        original = image_renewal.renew

        def edit_before_reservation(**kwargs):
            self.save_choice(scope, 0, type="FIELD", field="website", mode="VALUE", value="https://edit.example.org/")
            return original(**kwargs)

        with patch.object(image_renewal, "renew", side_effect=edit_before_reservation):
            with self.assertRaisesMessage(review.ReviewError, "STALE_REVISION"):
                search_selection.dispatch(**scope, expected_revision=0, purpose="IMAGE")
        self.images.assert_not_called()
        self.assertFalse(ImportImageRenewal.objects.exists())

    @override_settings(BRAVE_SHARED_BUDGET_ENABLED=True, CANONICAL_WRITER_ENABLED=True)
    def test_unchanged_public_actor_with_image_home_may_prefetch_once(self):
        from crm.models import OrganizationTenantAssignment
        from crm.services import image_home
        from crm.services.import_v2 import search_selection
        actor = self.actor("Festivalarena", is_published=True)
        assignment = OrganizationTenantAssignment.objects.get(organization=actor, tenant=self.tenant)
        actor.refresh_from_db()
        self.user.is_superuser = self.user.is_staff = True
        self.user.save()
        image_home.establish_legacy_home(expected_stamp=str(actor.canonical_write_stamp), operation_id=str(uuid4()),
                                         approval_reference="Synthetic only", code_baseline="a"*40,
                                         sharing_domain_id=self.tenant.sharing_domain_id, entity_type="organization",
                                         entity_id=actor.pk, assignment_id=assignment.pk, **self.ctx)
        self.user.is_superuser = self.user.is_staff = False
        self.user.save()
        scope = self.deferred_scope(actor.name)
        target, = review.detail(**scope)["matches"]
        self.save_choice(scope, 0, type="IDENTITY", mode="EXISTING", target_id=actor.pk,
                         target_stamp=target["stamp"])
        with patch.object(image_renewal, "_transport", return_value=("NO_RESULT", "")) as images:
            self.assertEqual(search_selection.dispatch(**scope, expected_revision=1, purpose="IMAGE")["status"],
                             "NO_RESULT")
            self.assertEqual(search_selection.dispatch(**scope, expected_revision=1, purpose="IMAGE")["status"],
                             "USED")
            images.assert_called_once()

    @override_settings(BRAVE_SHARED_BUDGET_ENABLED=True)
    def test_approved_known_site_can_fill_missing_social_without_repeating_domain(self):
        from crm.services.import_v2 import search_selection, enrichment
        actor = self.actor("Lydfestivalen", is_published=True, website_url="https://example.org/")
        scope = self.deferred_scope(actor.name)
        selected = self.save_choice(scope, 0, type="IDENTITY", mode="EXISTING", target_id=actor.pk,
                                    target_stamp=review.detail(**scope)["matches"][0]["stamp"])
        self.assertEqual(selected["site_search"]["status"], "DISABLED")
        self.assertEqual(selected["site_search"]["purposes"]["SOCIAL"], "AVAILABLE")
        with patch.object(enrichment,"official_lookup",return_value=("FOUND",{
            "source":{"url":actor.website_url},"values":{"social_links":[
                "https://www.facebook.com/lydfest/","https://www.instagram.com/lydfest/"]},
        })):
            self.assertEqual(search_selection.dispatch(**scope,expected_revision=1,purpose="PAGE")["status"],"FOUND")
        # Two populated platforms must not suppress research for the remaining three.
        with patch.object(site_search, "_lookup", return_value=("EMPTY", [])) as social:
            self.assertEqual(search_selection.dispatch(**scope,expected_revision=1,purpose="SOCIAL")["status"],"EMPTY")
            social.assert_called_once()
            self.assertEqual((social.call_args.args[0], social.call_args.args[2]), (actor.name, "SOCIAL"))

    @override_settings(BRAVE_SHARED_BUDGET_ENABLED=True)
    def test_all_five_channels_stop_the_social_lookup(self):
        from crm.services.import_v2 import search_selection, enrichment
        actor = self.actor("Fjordfestivalen", is_published=True, website_url="https://example.org/")
        scope = self.deferred_scope(actor.name)
        self.save_choice(scope, 0, type="IDENTITY", mode="EXISTING", target_id=actor.pk,
                         target_stamp=review.detail(**scope)["matches"][0]["stamp"])
        links = ["https://" + link for link in (
            "facebook.com/fjord", "instagram.com/fjord", "youtube.com/@fjord",
            "tiktok.com/@fjord", "linkedin.com/company/fjord")]
        with patch.object(enrichment, "official_lookup", return_value=("FOUND", {
                "source":{"url":actor.website_url}, "values":{"social_links":links}})):
            self.assertEqual(search_selection.dispatch(**scope, expected_revision=1, purpose="PAGE")["status"], "FOUND")
        with patch.object(site_search, "_lookup",side_effect=AssertionError):
            self.assertEqual(search_selection.dispatch(**scope,expected_revision=1,purpose="SOCIAL")["status"],"NOT_PLANNED")
