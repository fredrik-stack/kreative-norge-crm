"""Synthetic regressions for per-tab owners, previews, revision recovery and the final write."""
import io
import zipfile
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_completion, test_import_sheets, test_import_v2_start as fixture
from crm.models import (ImportCompletion, ImportDraftRevision, ImportFileSnapshot, ImportJob,
                        ImportReviewRevision, Organization, OrganizationPerson, Person, PersonContact)
from crm.services.import_v2 import analysis, candidates, completion, jobs, review, rules, schema, sources, storage

HEADERS = ("Navn", "Adresse", "Sted", "Fylke", "Telefonnummer", "Epostadresse", "Hvor vil du delta?")


def people(count):
    return [[f"Prøvedeltaker {i:02}", f"test{i}@example.org", f"+120255501{i:02}"] for i in range(1, count+1)]


def workshop(headers=HEADERS, extra=None, styled=True):
    rows = [dict(zip(HEADERS, [name, "Eksempelveien", "Bodø", "Nordland", phone, email, "Alta"]))
            for name, email, phone in people(29)]
    with patch.object(schema, "SHEETS", {"Liste": headers}), patch.object(schema, "VERSION", ""):
        content = fixture.package({"Liste": rows})
    stream = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(content)) as original, zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as result:
        for path in original.namelist():
            data = original.read(path)
            if path == "xl/worksheets/sheet1.xml":
                if styled:
                    data = data.replace(b"</row>", b'<c r="H1" s="4"/></row>', 1)
                if extra:
                    row, markup = extra
                    start = data.index(f'<row r="{row}">'.encode())
                    data = data[:start]+data[start:].replace(b"</row>", markup+b"</row>", 1)
            result.writestr(path, data)
    return stream.getvalue()


def participants(email="E-post", phone="Telefon"):
    return {"profile_type":"person", "entities":{"PERSONER":{"full_name":"Navn"}}, "contacts":[
        {"column":email, "kind":"EMAIL", "owners":"person"},
        {"column":phone, "kind":"PHONE", "owners":"person"},
    ]}


class FileMappingTests(SimpleTestCase):
    def test_excel_ignores_only_the_completely_empty_suffix(self):
        parsed = sources.inspect(workshop(extra=(30,b'<c r="J30" s="4"/>')), "XLSX")
        self.assertEqual(parsed, sources.inspect(workshop(styled=False), "XLSX"))
        table = parsed["sheets"]["Liste"]
        self.assertEqual(table["headers"], list(HEADERS))
        self.assertEqual([row["row"] for row in table["rows"]], list(range(2,31)))
        self.assertEqual([list(row["values"].values()) for row in table["rows"]],
                         [[name, "Eksempelveien", "Bodø", "Nordland", tel, email, "Alta"]
                          for name, email, tel in people(29)])
        mapping = participants("Epostadresse","Telefonnummer")
        mapping["entities"]["STEDER"] = {"original_place_value":"Sted", "region":"Fylke"}
        mapping["ignored"] = ["Adresse","Hvor vil du delta?"]
        values = candidates.build(parsed, "CUSTOM", {"Liste":mapping})["candidates"]
        self.assertEqual([row["type"] for row in values], ["person","place"]*29)
        for person, place in zip(values[::2], values[1::2]):
            self.assertEqual(len(person["contacts"]),2)
            self.assertEqual(place["fields"], {"entity_type":"person","entity_source_id":person["source_id"],
                                               "original_place_value":"Bodø","region":"Nordland"})

    def test_bad_headers_identify_columns_without_retaining_a_row_or_moving_cells(self):
        for data, expected in [
            (workshop(extra=(2,b'<c r="H2"><v>0</v></c>')), {"columns":["H"]}),
            (workshop(extra=(30,b'<c r="H30"><v>1</v></c>')), {"columns":["H"]}),
            (workshop(HEADERS[:2]+("",)+HEADERS[3:]), {"columns":["C"]}),
            (workshop(HEADERS[:-1]+("Navn",)), {"duplicate":"Navn","columns":["A","G"]}),
        ]:
            with self.assertRaisesMessage(sources.SourceError, "SOURCE_HEADERS_REQUIRED_UNIQUE") as caught:
                sources.inspect(data, "XLSX")
            self.assertEqual(caught.exception.detail, expected | {"sheet":"Liste"})
        with self.assertRaisesMessage(sources.SourceError,"XLSX_FORMULA_REQUIRES_VALUES"):
            sources.inspect(workshop(extra=(30,b'<c r="H30"><f>1+1</f></c>')), "XLSX")

    def test_duplicate_names_shared_email_and_one_channel_keep_physical_owners(self):
        for label in ["Epostadresse","E-postadresse","E-post","Epost","Email"]:
            with self.subTest(label=label):
                source=sources.inspect((f"Navn;{label};Mobil\nLik person;a@example.org;\n"
                                       "Lik person;a@example.org;+12025550109\n;;+12025550108").encode(),"CSV")
                suggested=candidates.mapping_suggestions(source)["CSV"]
                self.assertEqual([row.get("channel") for row in suggested],[None,"EMAIL","PHONE"])
                result=candidates.build(source,"CUSTOM",{"CSV":participants(label,"Mobil")})
                people=result["candidates"]
                self.assertEqual([row["source_id"] for row in people],["CSV:2:person","CSV:3:person","CSV:4:person"])
                self.assertEqual([len(row["contacts"]) for row in people],[1,2,1])
                self.assertEqual(len({c["contact_source_id"] for row in people for c in row["contacts"]}),4)
                self.assertIn("NAME_REQUIRES_REVIEW",[p["code"] for p in people[2]["problems"]])

    def test_participation_is_not_a_place_or_profile(self):
        source = sources.inspect("Navn;Hvor vil du delta?\nPerson;Nord".encode(),"CSV")
        for field in ("region", "original_place_value"):
            spec = {"profile_type":"person", "entities":{
                "PERSONER":{"full_name":"Navn"},"STEDER":{field:"Hvor vil du delta?"}}}
            with self.assertRaisesMessage(sources.SourceError, "ATTENDANCE_NOT_PROFILE"):
                candidates.build(source,"CUSTOM",{"CSV":spec})

    def test_mixed_aliases_multiple_contacts_and_phone_region(self):
        source = sources.inspect(("Aktørnavn;Personnavn;Telefon;Epost;Email 2;Mobil;Rolle\n"
                                  "Prøvescene;Prøveperson;  +12025550103 ;a@example.org;b@example.org;41234567;Kontakt\n"
                                  "Annen scene;Annen person;22345678;c@example.org;;;Kontakt\n").encode(),"CSV")
        self.assertEqual(candidates.suggested_profile(source["sheets"]["CSV"]),"mixed")
        self.assertEqual([v.get("channel") for v in candidates.mapping_suggestions(source)["CSV"]],
                         [None,None,"PHONE","EMAIL","EMAIL","PHONE",None])
        mapping = {"CSV":{"profile_type":"mixed", "entities":{"PERSONER":{"full_name":"Personnavn"},
                   "AKTØRER":{"name":"Aktørnavn"}, "KOBLINGER":{"role":"Rolle"}}, "contacts":[
                       {"column":"Telefon","kind":"PHONE","owners":{"2":"person","3":"actor"}},
                       {"column":"Epost","kind":"EMAIL","owners":{"2":"person","3":"actor"}},
                       {"column":"Email 2","kind":"EMAIL","owners":"person"},
                       {"column":"Mobil","kind":"PHONE","owners":"person"}]}}
        built = candidates.build(source,"CUSTOM",mapping)
        actor, person, link, other, second, _ = built["candidates"]
        self.assertEqual(len(person["contacts"]),4)
        self.assertEqual(len({row["contact_source_id"] for row in person["contacts"]}),4)
        self.assertEqual([row["refs"][0]["mapping"]["contact_value"] for row in person["contacts"]],
                         ["Telefon","Epost","Email 2","Mobil"])
        self.assertEqual(second["contacts"],[])
        self.assertEqual(other["fields"]["email"],"c@example.org")
        self.assertEqual(link["fields"]["actor_source_id"],actor["source_id"])
        self.assertEqual(link["fields"]["person_source_id"],person["source_id"])
        payload = built | {"settings":{"phone_country":"","enrichment":"NONE"},"rules":[]}
        payload["selection"] = rules.select(payload,{"scope":"FILTERED","type":"person","filter":"PHONE_COUNTRY"})
        self.assertEqual(payload["selection"]["target_keys"],[person["key"]])
        rules.set_rule(payload,field="phone_country",mode="REPLACE",value="NO")
        phones = rules.effective(payload)[1]["contacts"]
        self.assertEqual(phones[0]["contact_value"],"  +12025550103 ")
        self.assertNotIn("contact_country",phones[0])
        self.assertEqual(phones[3]["contact_country"],"NO")
        mapping["CSV"]["contacts"][0]["owners"].pop("2")
        with self.assertRaisesMessage(sources.SourceError,"CONTACT_OWNER_REQUIRED"):
            candidates.build(source,"CUSTOM",mapping)

    def test_ambiguous_names_never_propose_an_actor_or_create_one_from_an_email(self):
        source = sources.inspect("Navn,E-post,Telefon\nDeltaker,test@example.org,+12025550103".encode(),"CSV")
        self.assertIsNone(candidates.suggested_profile(source["sheets"]["CSV"]))
        self.assertTrue(all(row["target"] is None for row in candidates.mapping_suggestions(source)["CSV"]))
        spec = participants()
        spec["entities"]["AKTØRER"] = {"email":"E-post"}
        spec["contacts"] = spec["contacts"][1:]
        with self.assertRaisesMessage(sources.SourceError,"PROFILE_TYPE_CONFLICT"):
            candidates.build(source,"CUSTOM",{"CSV":spec})
        spec["profile_type"]="mixed"
        with self.assertRaisesMessage(sources.SourceError,"ACTOR_OWNER_MISSING"):
            candidates.build(source,"CUSTOM",{"CSV":spec})


@override_settings(**fixture.FLAGS, IMPORT_V2_ANALYSIS_ENABLED=True, IMPORT_V2_MATCHING_ENABLED=True,
                   IMPORT_V2_ENRICHMENT_ENABLED=True, IMPORT_V2_IMAGE_PREP_ENABLED=True, IMPORT_V2_DASHBOARD_ENABLED=True,
                   IMPORT_V2_REVIEW_ENABLED=True, CANONICAL_WRITER_ENABLED=True, CONTACT_WRITER_ENABLED=True,
                   SHARED_EDITORIAL_TAGS_ENABLED=True, TENANT_NOTE_OVERLAYS_ENABLED=True,
                   IMPORT_V2_IMAGE_NETWORK_ENABLED=False, IMPORT_V2_ENRICHMENT_FETCH_ENABLED=False,
                   IMPORT_GOOGLE_CLIENT_ID="1234-synthetic.apps.googleusercontent.com")
class MappingJourneyTests(TransactionTestCase):
    setUp = test_import_completion.CompletionTests.setUp
    create = fixture.ImportStartTests.create
    command = fixture.ImportStartTests.command

    def start(self,state):
        scope = dict(self.ctx, job_id=state["id"])
        analysis.start(**scope, expected_revision=state["revision"], operation_id=uuid4())
        while analysis.run_one():
            pass
        return dict(scope, revision=state["revision"])

    def test_person_list_from_checkin_and_sheets_reopens_with_the_right_channels(self):
        for count,kind,branch,sheet in [(11,"XLSX","CHECKIN","Liste"), (12,"GOOGLE_SHEET","CUSTOM","Fanen")]:
            with self.subTest(kind=kind):
                names = [[f"{kind} {name}",kind.lower()+email,f"+12025550{(i+100 if count==11 else i+140):03}"]
                         for i,(name,email,tel) in enumerate(people(count))]
                headers = ["Navn","E-post","Telefon"]
                if kind == "XLSX":
                    with patch.object(schema,"VERSION",""),patch.object(schema,"SHEETS",{sheet:headers}):
                        content = fixture.package({sheet:[dict(zip(headers,row)) for row in names]})
                else:
                    content = test_import_sheets.copy((sheet,[headers]+names))
                state = self.create(format=kind,branch=branch,content=content)
                context = self.ctx | {"job_id":state["id"]}
                before = Organization.objects.count(),OrganizationPerson.objects.count()
                mapped = self.command(state,{"kind":"MAPPING","mapping":{sheet:participants()}})
                with override_settings(IMPORT_GOOGLE_CLIENT_ID=""):
                    current = jobs.read(**context)
                    self.assertEqual(current,mapped)
                    self.assertEqual(current["summary"]["counts"],dict(actor=0,person=count,link=0,place=0))
                    ids = [contact["contact_source_id"] for row in current["payload"]["candidates"] for contact in row["contacts"]]
                    self.assertEqual(len(set(ids)),count*2)
                    self.start(current)
                    revised=self.command(current,{"kind":"SETTINGS","settings":self.choices,"new_analysis":True})
                    scope=self.start(revised)
                    for ordinal in range(count):
                        detail = review.detail(**scope,ordinal=ordinal)
                        self.assertEqual([c["contact_source_id"] for c in detail["candidate"]["contacts"]],ids[ordinal*2:ordinal*2+2])
                        review.save(**scope,ordinal=ordinal,expected_revision=0,operation_id=uuid4(),command={"type":"APPROVE"})
                    plan = completion.plan(**scope)
                    self.assertEqual(plan["public_changes"],[])
                    self.assertTrue(plan["version"])
                    op = uuid4()
                    receipt = completion.finish(**scope,operation_id=op,version=plan["version"],public_confirmation=None)
                    self.assertEqual(receipt,completion.result(**context))
                    self.assertEqual(receipt,completion.finish(**scope,operation_id=op,version=plan["version"],public_confirmation=None))
                    self.assertEqual(ImportCompletion.objects.filter(job_id=state["id"]).count(),1)
                    self.assertEqual(storage.read(ImportFileSnapshot.objects.get(job_id=state["id"])),content)
                    self.assertEqual((Organization.objects.count(), OrganizationPerson.objects.count()),before)
                    for name,email,phone in names:
                        person=Person.objects.get(full_name=name)
                        values=PersonContact.objects.filter(person=person,tenant=self.tenant)
                        self.assertEqual(set(values.values_list("type","value","is_public")),
                                         {("EMAIL",email,False),("PHONE",phone,False)})

    def test_api_blocks_ambiguous_legacy_submission_without_a_profile_type(self):
        state=self.create(format="CSV",branch="CUSTOM",content="Navn;E-post\nDeltaker;a@example.org".encode())
        api=APIClient()
        api.force_authenticate(self.user)
        endpoint=f'/api/tenants/{self.tenant.pk}/import-v2/jobs/{state["id"]}/'
        mapping={"CSV":{"entities":{"AKTØRER":{"name":"Navn","email":"E-post"}}}}
        result=api.put(endpoint,{"operation_id":str(uuid4()),"expected_revision":state["revision"],
                                 "action":{"kind":"MAPPING","mapping":mapping}},format="json")
        self.assertEqual(result.status_code,400)
        self.assertEqual(result.data["code"],"PROFILE_TYPE_REQUIRED")
        self.assertEqual(jobs.read(**self.ctx,job_id=state["id"])["revision"],state["revision"])

    def test_correction_reuses_only_verifiable_choice_without_identity_or_approval(self):
        source="Aktørnavn;Nytt navn;Beskrivelse;Sted\nSynth;Another;Kort tekst;Bodø"
        state=self.create(format="CSV",branch="CUSTOM",content=source.encode())
        original={"profile_type":"actor","entities":{"AKTØRER":{"name":"Aktørnavn","description":"Beskrivelse"}},
                  "ignored":["Nytt navn","Sted"]}
        state=self.command(state,{"kind":"MAPPING","mapping":{"CSV":original}})
        scope=self.start(state)
        review.save(**scope,ordinal=0,expected_revision=0,operation_id=uuid4(),
                    command={"type":"FIELD","field":"description","mode":"IMPORT","index":None})
        review.save(**scope,ordinal=0,expected_revision=1,operation_id=uuid4(),command={"type":"APPROVE"})
        for name,ignored,expected in [("Aktørnavn","Nytt navn",["description"]),("Nytt navn","Aktørnavn",[])]:
            mapping={"CSV":{"profile_type":"actor","entities":{"AKTØRER":{"name":name,"description":"Beskrivelse"},
                     "STEDER":{"original_place_value":"Sted"}},"ignored":[ignored]}}
            preview=jobs.preview_mapping(**self.ctx,job_id=state["id"],expected_revision=state["revision"],mapping=mapping)
            state=self.command(state,{"kind":"REMAP","mapping":mapping,"basis":preview["basis"]})
            scope=self.start(state)
            current=review.detail(**scope,ordinal=0)
            self.assertEqual(current["can_reuse_fields"],expected)
            self.assertEqual(current["review"]["status"],"OPEN")
            self.assertNotIn("identity",current["review"]["decisions"])

    def test_preview_correction_and_changed_approval_cannot_fork_the_job(self):
        state=self.create(format="CSV",branch="CUSTOM",content="Navn;Annet navn;E-post;Telefon\nEn scene;Deltaker;a@example.org;+12025550107".encode())
        context=self.ctx|dict(job_id=state["id"])
        old={"CSV":{"entities":{"AKTØRER":{"name":"Navn","email":"E-post","phone":"Telefon"}},"ignored":["Annet navn"]}}
        state=self.command(state,{"kind":"MAPPING","mapping":old})
        state=self.command(state,{"kind":"RULE","field":"internal_tags","mode":"ADD","value":["test"]})
        scope=self.start(state)
        review.save(**scope,ordinal=0,expected_revision=0,operation_id=uuid4(),command={"type":"UNRESOLVED"})
        mapping={"CSV":participants()|{"ignored":["Annet navn"]}}
        api=APIClient()
        api.force_authenticate(self.user)
        endpoint=f'/api/tenants/{self.tenant.pk}/import-v2/jobs/{state["id"]}/source/'
        def preview():
            value=api.post(endpoint,{"expected_revision":state["revision"],"mapping":mapping},format="json")
            self.assertEqual(value.status_code,200)
            return value.data
        initial=preview()
        self.assertEqual((initial["before"]["actor"],initial["counts"]["actor"],initial["counts"]["person"]),(1,0,1))
        self.assertEqual(initial["removed_rules"],["internal_tags"])
        self.assertEqual(jobs.read(**context)["revision"],state["revision"])
        self.assertEqual(api.post(endpoint,{"sheet":"CSV","column":"Telefon"},format="json").data["values"],
                         [{"row":2,"value":"+12025550107"}])
        cmd={"kind":"REMAP","mapping":mapping,"basis":initial["basis"]}
        review.save(**scope,ordinal=0,expected_revision=1,operation_id=uuid4(),command={"type":"UNRESOLVED"})
        with self.assertRaisesMessage(jobs.DraftError,"MAPPING_PREVIEW_CHANGED"):
            self.command(state,cmd)
        op=uuid4()
        cmd.update(basis=preview()["basis"])
        current=self.command(state,cmd,operation_id=op)
        retry=self.command(state,cmd,operation_id=op)
        self.assertEqual(current["revision"],retry["revision"])
        self.assertEqual(current["source_id"],state["source_id"])
        self.assertEqual(current["payload"]["rules"],[])
        self.assertEqual(ImportJob.objects.count(),1)
        self.assertEqual(ImportFileSnapshot.objects.count(),1)
        self.assertEqual(ImportReviewRevision.objects.count(),2)
        self.assertEqual(ImportDraftRevision.objects.get(job_id=state["id"],revision=state["revision"]).payload["mapping"],old)
        with self.assertRaisesMessage(jobs.DraftError,"STALE_REVISION"):
            review.detail(**scope,ordinal=0)
        self.assertFalse(ImportCompletion.objects.exists())
