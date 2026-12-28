import io,json,threading,uuid,zipfile,copy
from pathlib import Path
import tempfile
from xml.sax.saxutils import escape
from unittest.mock import patch
from django.test import TransactionTestCase,override_settings
from django.db import connection,InterfaceError,transaction,DatabaseError,close_old_connections
from rest_framework.test import APIClient
from django.core.files.uploadedfile import SimpleUploadedFile
from crm import test_places as place_fixtures
from crm.test_phase6a1_foundation import fixture_bound
from crm.models import ImportJob,ImportDraftRevision,ImportFileSnapshot,Tenant,Organization,Person,TenantMembership,SharingAgreementAcceptance
from crm.services.import_v2 import jobs,sources,schema,rules,candidates

FLAGS=dict(IMPORT_V2_ENABLED=True,STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,SECURE_SSL_REDIRECT=False)

def package(rows):
 data=sources.template();out=io.BytesIO()
 with zipfile.ZipFile(io.BytesIO(data)) as old,zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as new:
  for name in old.namelist():
   content=old.read(name)
   if name.startswith('xl/worksheets/'):
    index=int(name.rsplit('sheet',1)[1].split('.')[0])-1;sheet=list(schema.SHEETS)[index];fields=schema.SHEETS[sheet]
    xml=content.decode();extra=''
    for number,row in enumerate(rows.get(sheet,[]),2):
     extra+='<row r="%d">'%number+''.join('<c r="'+chr(65+i)+str(number)+'" t="inlineStr"><is><t>'+escape(str(row.get(field,'')))+'</t></is></c>' for i,field in enumerate(fields))+'</row>'
    content=xml.replace('</sheetData>',extra+'</sheetData>').encode()
   new.writestr(name,content)
 return out.getvalue()

@override_settings(**FLAGS)
class ImportStartTests(TransactionTestCase):
 def setUp(self):
  place_fixtures.PlaceTests.setUp(self);self.user.is_superuser=False;self.user.is_staff=False;self.user.save()
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.options=override_settings(IMPORT_PRIVATE_ROOT=str(Path(self.tmp.name).resolve()));self.options.enable();self.addCleanup(self.options.disable)
  self.ctx={'user_id':self.user.pk,'tenant_id':self.tenant.pk}
  self.choices={'name':'Synthetic import','reviewer_id':self.user.pk,'phone_country':'','enrichment':'NONE'}
 def create(self,rows=None,**kw):
  return jobs.create(**self.ctx,**(dict(operation_id=str(uuid.uuid4()),content=package(rows or {'AKTØRER':[{'actor_source_id':'a','name':'Synthetic actor'}]}),format='XLSX',branch='PACKAGE',settings_value=self.choices,target_tenant_id=self.tenant.pk)|kw))
 def command(self,state,action,**kw):return jobs.update(job_id=state['id'],**self.ctx,**(dict(expected_revision=state['revision'],operation_id=str(uuid.uuid4()),action=action)|kw))
 def test_downloaded_guide_and_country_codes_match_the_live_contract(self):
  api=APIClient()
  api.force_authenticate(self.user)
  base=f"/api/tenants/{self.tenant.pk}/import-v2/"
  response=api.get(base+"download/prompt/")
  self.assertEqual(response.status_code,200)
  self.assertEqual(response.content.decode('utf-8'),schema.ai_prompt())
  self.assertEqual(response["Content-Type"],"text/plain; charset=utf-8")
  context=api.get(base+"context/").json()
  self.assertEqual(set(context["calling_codes"]),set(context["countries"]))
  self.assertEqual(context["calling_codes"]["NL"],31)
  self.assertEqual(context["calling_codes"]["CA"],context["calling_codes"]["US"])
 def test_preflight_counts_effective_enrichment_per_included_profile(self):
  state=self.create({'AKTØRER':[{'actor_source_id':'a','name':'Act One'},{'actor_source_id':'b','name':'Act Two'}],
                     'PERSONER':[{'person_source_id':'p','full_name':'Person One'}]})
  state=self.command(state,{'kind':'SELECT','selection':{'scope':'TYPE','type':'actor'}})
  state=self.command(state,{'kind':'RULE','field':'enrichment','mode':'REPLACE','value':'TARGETED'})
  self.assertEqual(state['summary']['enrichment_counts'],{'TARGETED':2,'EXTENDED':0,'NONE':1})
  state=self.command(state,{'kind':'RULE','field':'enrichment','mode':'KEEP','value':''})
  self.assertEqual(state['summary']['enrichment_counts'],{'TARGETED':0,'EXTENDED':0,'NONE':3})

 def test_package_template_prompt_contract_multi_contact_blank_false_and_reopen(self):
  rows={'AKTØRER':[{'actor_source_id':'a','name':'Synthetic actor','is_published':'false'}],
  'PERSONER':[{'person_source_id':'p','full_name':'Synthetic person','contact_source_id':f'c{i}','contact_type':'PHONE','contact_value':f'12345{i}','contact_primary':'false'}for i in range(5)]+[{'person_source_id':'empty','full_name':'No contact'}],
  'KOBLINGER':[{'link_source_id':'l','actor_source_id':'a','person_source_id':'p','contact_source_id':'c0','publish_person':'false','publish_contact':''}],
  'STEDER':[{'place_assignment_source_id':'s','entity_type':'actor','entity_source_id':'a','original_place_value':'Bodø','country_code':'NO'}]}
  state=self.create(rows);again=jobs.read(job_id=state['id'],**self.ctx)
  self.assertEqual(again,state);self.assertEqual(state['summary']['counts'],{'actor':1,'person':2,'link':1,'place':1})
  people=[c for c in state['payload']['candidates'] if c['type']=='person'];self.assertEqual(len(people[0]['contacts']),5);self.assertEqual(people[1]['contacts'],[])
  link=next(c for c in state['payload']['candidates']if c['type']=='link');self.assertIs(link['fields']['publish_person'],False);self.assertNotIn('publish_contact',link['fields'])
  self.assertIn(schema.VERSION,schema.ai_prompt());self.assertEqual(sources.inspect(sources.template(),'XLSX')['contract'],schema.VERSION)
  self.assertEqual(Organization.objects.count(),0);self.assertEqual(Person.objects.count(),0)
 def test_conflicts_and_reference_errors_are_retained_for_review(self):
  state=self.create({'PERSONER':[{'person_source_id':'p','full_name':'One','contact_source_id':'c','contact_type':'PHONE','contact_value':'123'},{'person_source_id':'p','full_name':'Other'},{'person_source_id':'q','full_name':'Q','contact_source_id':'c','contact_type':'PHONE','contact_value':'234'}], 'KOBLINGER':[{'link_source_id':'l','actor_source_id':'missing','person_source_id':'q','contact_source_id':'c'},{'link_source_id':'l','actor_source_id':'other','person_source_id':'p'}]})
  person=state['payload']['candidates'][0];self.assertEqual(person['conflicts']['full_name'],['One','Other']);self.assertNotIn('full_name',person['fields'])
  codes={p['code']for c in state['payload']['candidates']for p in c['problems']};self.assertTrue({'CONFLICTING_SOURCE_VALUES','CONTACT_ID_OWNER_CONFLICT','LINK_ID_PAIR_CONFLICT','INVALID_REFERENCE'}<=codes)
 def test_explicit_csv_mapping_and_checkin_xlsx_share_contract(self):
  state=self.create(content='Navn;Region;Mobil / kontor\nSynthetic;Bodø;12345678\n'.encode(),format='CSV',branch='CUSTOM')
  self.assertFalse(state['payload']['mapping_complete'])
  detail=jobs.source_details(job_id=state['id'],**self.ctx);self.assertIsNone(detail['suggestions']['CSV'][1]['target'])
  mapping={'CSV':{'entities':{'AKTØRER':{'name':'Navn'},'STEDER':{'original_place_value':'Region'}},'ignored':[],'deferred':['Mobil / kontor']}}
  state=self.command(state,{'kind':'MAPPING','mapping':mapping});self.assertTrue(state['payload']['mapping_complete']);self.assertEqual(state['summary']['counts']['actor'],1)
  self.assertEqual(next(c for c in state['payload']['candidates']if c['type']=='place')['fields']['entity_type'],'actor')
  self.assertIn('DEFERRED_COLUMN_REQUIRES_REVIEW',{p['code']for c in state['payload']['candidates']for p in c['problems']})
  with self.assertRaises(sources.SourceError):self.command(state,{'kind':'MAPPING','mapping':{'CSV':{'entities':{'AKTØRER':{'name':'Navn'}}}}})
 def test_mixed_phones_and_place_owner_follow_physical_rows(self):
  content=('Aktørnavn;Personnavn;Mobil / kontor;Distrikt\n'
           'Scene A;Person A;12345678;Bodø\nScene B;Person B;22345678;BODØ\n'
           'Scene C;Person C;;\nScene D;Person D;42345678;\n').encode()
  state=self.create(content=content,format='CSV',branch='CUSTOM')
  suggestions=jobs.source_details(job_id=state['id'],**self.ctx)['suggestions']['CSV']
  self.assertEqual([row['row'] for row in suggestions[2]['phones']],[2,3,5])
  self.assertEqual([column['target'] for column in suggestions],[['AKTØRER','name'],['PERSONER','full_name'],None,None])
  entities={'AKTØRER':{'name':'Aktørnavn'},'PERSONER':{'full_name':'Personnavn'},'STEDER':{'original_place_value':'Distrikt'}}
  phone={'column':'Mobil / kontor','owners':{'2':'actor','3':'person','5':'omit'}}
  selection={'entities':entities,'phone':phone,'place_owner':'actor'}
  def action(changes):
   return {'kind':'MAPPING','mapping':{'CSV':selection|changes}}
  for changes,reason in [
    ({'phone':phone|{'owners':{'2':'actor'}}},'PHONE_OWNER_REQUIRED'),
    ({'phone':phone|{'owners':phone['owners']|{'4':'actor'}}},'PHONE_OWNER_REQUIRED'),
    ({'place_owner':None},'PLACE_OWNER_REQUIRED'),
    ({'entities':entities|{'AKTØRER':{'phone':'Aktørnavn'}}},'DUPLICATE_PHONE_MAPPING'),
  ]:
   with self.assertRaisesMessage(sources.SourceError,reason):self.command(state,action(changes))
  state=self.command(state,action({}))
  records=state['payload']['candidates']
  actors=[c for c in records if c['type']=='actor']
  self.assertEqual([c['fields'].get('phone') for c in actors],['12345678',None,None,None])
  people=[c for c in records if c['type']=='person']
  self.assertEqual([len(c['contacts']) for c in people],[0,1,0,0])
  contact=people[1]['contacts'][0]
  self.assertEqual((contact['contact_type'],contact['contact_value']),('PHONE','22345678'))
  self.assertEqual(contact['refs'][0]['mapping']['contact_value'],'Mobil / kontor')
  self.assertEqual([c['fields']['entity_source_id'] for c in records if c['type']=='place'],[c['source_id'] for c in actors[:2]])
  self.assertEqual(jobs.read(job_id=state['id'],**self.ctx)['payload']['mapping'],{'CSV':selection})
  state=self.command(state,{'kind':'RULE','field':'place_mode','mode':'REPLACE','value':'GROUP_EQUAL'})
  effect=state['summary']['effects'][0]
  self.assertEqual((effect['profiles'],effect['place_values']),(2,1))

 def test_all_three_filters_actor_person_zero_and_nonzero_all_four_groups(self):
  for kind in ('actor','person'):
   sheet='AKTØRER'if kind=='actor'else'PERSONER';identity='actor_source_id'if kind=='actor'else'person_source_id';name='name'if kind=='actor'else'full_name'
   rows=[{identity:str(i),name:'Synthetic', 'phone':'12345','contact_source_id':'c'+str(i),'contact_type':'PHONE','contact_value':'12345'}for i in range(3)]
   # Strip fields not in this sheet's contract.
   rows=[{k:v for k,v in r.items()if k in schema.SHEETS[sheet]}for r in rows]
   state=self.create({sheet:rows,'STEDER':[{'place_assignment_source_id':str(i),'entity_type':kind,'entity_source_id':str(i),'original_place_value':'Bodø'}for i in range(3)]})
   for filter in schema.FILTERS:
    state=self.command(state,{'kind':'SELECT','selection':{'scope':'FILTERED','type':kind,'filter':filter}})
    original=list(state['payload']['selection']['target_keys'])
    for field,value in [('category','musikk'),('phone_country','NO'),('enrichment','TARGETED'),('place_mode','GROUP_EQUAL')]:
     state=self.command(state,{'kind':'RULE','field':field,'mode':'REPLACE','value':value});self.assertEqual(state['payload']['selection']['target_keys'],original)
    # New selection explicitly recalculates against earlier saved choices.
    state=self.command(state,{'kind':'SELECT','selection':{'scope':'FILTERED','type':kind,'filter':'MISSING_CATEGORY'}})
    self.assertEqual(state['summary']['selection_count'],0)
    state=self.command(state,{'kind':'RULE','field':'enrichment','mode':'REPLACE','value':'EXTENDED'})
    self.assertEqual(state['summary']['selection_count'],0)
    self.assertTrue(any(e['count']==0 for e in state['summary']['effects']))
 def test_fixed_selection_all_500_not_page_and_place_is_profile_local(self):
  state=self.create({'AKTØRER':[{'actor_source_id':str(i),'name':'Synthetic','category':''if i<450 else'Unknown category'}for i in range(500)],'STEDER':[{'place_assignment_source_id':str(i),'entity_type':'actor','entity_source_id':str(i),'original_place_value':'Bodø'}for i in range(500)]})
  state=self.command(state,{'kind':'SELECT','selection':{'scope':'FILTERED','type':'actor','filter':'MISSING_CATEGORY'}});self.assertEqual(state['summary']['selection_count'],450)
  state=self.command(state,{'kind':'RULE','field':'category','mode':'REPLACE','value':'musikk'})
  state=self.command(state,{'kind':'RULE','field':'place_mode','mode':'REPLACE','value':'GROUP_EQUAL'})
  effective=rules.effective(state['payload']);self.assertEqual(sum(c['fields'].get('place_mode')=='GROUP_EQUAL'for c in effective),450)
  self.assertEqual(sum('place_mode'in c['fields']for c in effective if c['type']=='place'),0)
  self.assertEqual(next(e for e in state['summary']['effects']if e['field']=='place_mode')['place_values'],1)
 def test_cas_idempotence_lost_ack_readback_and_no_repeat_job(self):
  op=str(uuid.uuid4());content=package({'AKTØRER':[{'actor_source_id':'a','name':'Synthetic'}]})
  first=self.create(content=content,operation_id=op);self.assertEqual(self.create(content=content,operation_id=op)['id'],first['id']);self.assertEqual(ImportJob.objects.count(),1)
  before=first;op=str(uuid.uuid4());commit=connection._commit
  def lost():commit();raise InterfaceError('synthetic lost ack')
  action={'kind':'RULE','field':'enrichment','mode':'REPLACE','value':'TARGETED'}
  with patch.object(connection,'_commit',side_effect=lost):
   with self.assertRaisesMessage(jobs.DraftError,'READBACK'):self.command(first,action,operation_id=op)
  result=jobs.read_back(job_id=first['id'],operation_id=op,**self.ctx);self.assertTrue(result['committed']);self.assertEqual(result['ack_revision'],2)
  self.assertEqual(self.command(before,action,operation_id=op)['ack_revision'],2)
  with self.assertRaisesMessage(jobs.DraftError,'STALE_REVISION'):self.command(before,action)
  self.assertEqual(ImportDraftRevision.objects.count(),2)
 def test_explicit_scope_authority_gates_and_no_superuser_fallback(self):
  state=self.create();self.membership.is_active=False;self.membership.save()
  self.user.is_superuser=True;self.user.save()
  with self.assertRaisesMessage(jobs.DraftError,'ACCESS_DENIED'):jobs.read(job_id=state['id'],**self.ctx)
  self.membership.is_active=True;self.membership.role='leser';self.membership.save()
  with self.assertRaises(jobs.DraftError):self.create()
  self.membership.role='redigerer';self.membership.save()
  from crm.models import SharingAgreementRevocation
  SharingAgreementRevocation.objects.create(acceptance=SharingAgreementAcceptance.objects.get(),actor=self.user)
  with self.assertRaises(jobs.DraftError):self.create()
 def test_api_private_routes_and_gate_off(self):
  client=APIClient();client.force_authenticate(self.user);url=f'/api/tenants/{self.tenant.pk}/import-v2/'
  response=client.get(url+'context/');self.assertEqual(response.status_code,200,response.content);self.assertIn('no-store',response['Cache-Control'])
  upload=SimpleUploadedFile('synthetic.xlsx',package({'AKTØRER':[{'actor_source_id':'a','name':'Synthetic'}]}))
  response=client.post(url+'jobs/',{'operation_id':str(uuid.uuid4()),'file':upload,'format':'XLSX','branch':'PACKAGE','settings':json.dumps(self.choices),'target_tenant_id':str(self.tenant.pk)},format='multipart');self.assertEqual(response.status_code,201,response.content)
  state=response.json();self.assertEqual(client.get(url+f'jobs/{state["id"]}/').status_code,200)
  with override_settings(IMPORT_V2_ENABLED=False):self.assertEqual(client.get(url+f'jobs/{state["id"]}/').status_code,404)
  self.assertEqual(client.get(f'/api/tenants/{self.tenant.pk+999}/import-v2/jobs/{state["id"]}/').status_code,403)
 def test_no_provider_or_profile_writer_used_and_revision_is_immutable(self):
  with patch('urllib.request.urlopen',side_effect=AssertionError('provider forbidden')):state=self.create()
  revision=ImportDraftRevision.objects.get()
  with self.assertRaises(DatabaseError),transaction.atomic():ImportDraftRevision.objects.filter(pk=revision.pk).update(payload={})
  self.assertEqual(Organization.objects.count(),0);self.assertEqual(Person.objects.count(),0)
 def test_link_keeps_multiple_channel_choices_without_false_conflict(self):
  state=self.create({'AKTØRER':[{'actor_source_id':'a','name':'Synthetic'}],'PERSONER':[{'person_source_id':'p','full_name':'Synthetic','contact_source_id':f'c{i}','contact_type':'PHONE','contact_value':'12345'}for i in range(2)],'KOBLINGER':[{'link_source_id':'l','actor_source_id':'a','person_source_id':'p','contact_source_id':'c0','publish_contact':'true'},{'link_source_id':'l','actor_source_id':'a','person_source_id':'p','contact_source_id':'c1','publish_contact':'false'}]})
  link=next(c for c in state['payload']['candidates']if c['type']=='link')
  self.assertEqual([(c['contact_source_id'],c['publish_contact'])for c in link['contact_choices']],[('c0',True),('c1',False)])
  self.assertEqual(link['conflicts'],{});self.assertEqual(link['problems'],[])
 def test_new_filter_target_set_never_replaces_previous_set_rule(self):
  state=self.create();state=self.command(state,{'kind':'SELECT','selection':{'scope':'FILTERED','type':'actor','filter':'MISSING_CATEGORY'}})
  first=state['payload']['selection']['selection_key'];state=self.command(state,{'kind':'RULE','field':'category','mode':'REPLACE','value':'musikk'})
  state=self.command(state,{'kind':'SELECT','selection':{'scope':'ALL'}})
  state=self.command(state,{'kind':'SELECT','selection':{'scope':'FILTERED','type':'actor','filter':'MISSING_CATEGORY'}})
  self.assertEqual(state['summary']['selection_count'],0);self.assertNotEqual(state['payload']['selection']['selection_key'],first)
  state=self.command(state,{'kind':'RULE','field':'category','mode':'REPLACE','value':'film'})
  self.assertEqual(rules.effective(state['payload'])[0]['fields']['category'],'musikk')
 def test_every_rule_can_be_withdrawn_without_removing_source_values(self):
  state=self.create({'AKTØRER':[{'actor_source_id':'a','name':'Synthetic','category':'Film','editorial_tags':'Source tag'}]})
  for field,value in [('category','musikk'),('subcategory','Musikere'),('editorial_tags',['Jazz']),('internal_tags',['Internal']),('phone_country','NO'),('enrichment','TARGETED'),('place_mode','GROUP_EQUAL')]:
   state=self.command(state,{'kind':'RULE','field':field,'mode':'REPLACE','value':value})
  for field in schema.RULE_FIELDS:state=self.command(state,{'kind':'RULE','field':field,'mode':'KEEP','value':''})
  self.assertEqual(state['payload']['rules'],[]);self.assertEqual(rules.effective(state['payload'])[0]['fields']['category'],'Film')
  self.assertEqual(jobs.read(job_id=state['id'],**self.ctx)['payload']['rules'],[])
 def test_duplicate_contact_blanks_preserve_country_and_explicit_false(self):
  rows=[{'person_source_id':'p','full_name':'Synthetic','contact_source_id':'c','contact_type':'PHONE','contact_value':'12345','contact_country':'NO','contact_primary':'false'},{'person_source_id':'p','full_name':'Synthetic','contact_source_id':'c','contact_type':'PHONE','contact_value':'12345','contact_country':'','contact_primary':''}]
  candidate=self.create({'PERSONER':rows})['payload']['candidates'][0]
  self.assertEqual(candidate['problems'],[]);self.assertEqual(candidate['contacts'][0]['contact_country'],'NO');self.assertIs(candidate['contacts'][0]['contact_primary'],False)
 def test_malformed_xlsx_boolean_is_not_a_false_publication_choice(self):
  for raw in ('','0','1','invalid'):
   data=package({'AKTØRER':[{'actor_source_id':'a','name':'Synthetic','is_published':'VALUE'}]});out=io.BytesIO()
   with zipfile.ZipFile(io.BytesIO(data))as old,zipfile.ZipFile(out,'w')as new:
    for name in old.namelist():
     content=old.read(name)
     if name=='xl/worksheets/sheet1.xml':content=content.replace(b'<c r="M2" t="inlineStr"><is><t>VALUE</t></is></c>',('<c r="M2" t="b"><v>'+raw+'</v></c>').encode())
     new.writestr(name,content)
   if raw=='invalid':
    with self.assertRaisesMessage(sources.SourceError,'INVALID_BOOLEAN'):sources.inspect(out.getvalue(),'XLSX')
   else:
    parsed=sources.inspect(out.getvalue(),'XLSX');value=parsed['sheets']['AKTØRER']['rows'][0]['values']['is_published'];self.assertEqual(value,{'':'','0':'false','1':'true'}[raw])
 def test_sql_cannot_commit_revision_pointer_without_history(self):
  state=self.create()
  from crm.models import ImportDraftState
  with self.assertRaises(DatabaseError),transaction.atomic():ImportDraftState.objects.filter(job_id=state['id']).update(revision=2)
  identity=ImportDraftState.objects.get(job_id=state['id']).pk
  with self.assertRaises(DatabaseError),transaction.atomic():ImportDraftState.objects.filter(job_id=state['id']).update(id=identity+100)
  self.assertEqual(jobs.read(job_id=state['id'],**self.ctx)['revision'],1)
 def test_concurrent_tabs_allow_exactly_one_revision_and_rollback_other(self):
  state=self.create();barrier=threading.Barrier(2);results=[]
  def write(value):
   close_old_connections();barrier.wait()
   try:results.append(self.command(state,{'kind':'RULE','field':'enrichment','mode':'REPLACE','value':value})['revision'])
   except jobs.DraftError as error:results.append(str(error))
   finally:close_old_connections()
  threads=[threading.Thread(target=write,args=(value,))for value in ('TARGETED','EXTENDED')]
  for t in threads:t.start()
  for t in threads:t.join(10)
  self.assertCountEqual(results,[2,'STALE_REVISION']);self.assertEqual(ImportDraftRevision.objects.count(),2)
 def test_sparse_xlsx_uses_physical_source_rows_and_rejects_duplicate_cells(self):
  data=package({'AKTØRER':[{'actor_source_id':'a','name':'Synthetic'}]});out=io.BytesIO()
  with zipfile.ZipFile(io.BytesIO(data))as old,zipfile.ZipFile(out,'w')as new:
   for name in old.namelist():
    content=old.read(name)
    if name=='xl/worksheets/sheet1.xml':
     import re
     content=re.sub(rb'([A-M])2"',rb'\g<1>7"',content).replace(b'<row r="2">',b'<row r="7">')
    new.writestr(name,content)
  state=self.create(content=out.getvalue());self.assertEqual(state['payload']['candidates'][0]['refs'][0]['row'],7)
  broken=io.BytesIO()
  with zipfile.ZipFile(io.BytesIO(out.getvalue()))as old,zipfile.ZipFile(broken,'w')as new:
   for name in old.namelist():
    content=old.read(name)
    if name=='xl/worksheets/sheet1.xml':content=content.replace(b'<c r="B7"',b'<c r="A7"')
    new.writestr(name,content)
  with self.assertRaisesMessage(sources.SourceError,'INVALID_CELL_REFERENCE'):sources.inspect(broken.getvalue(),'XLSX')
 def test_multi_tenant_same_domain_and_other_member_keep_private_jobs_separate(self):
  from django.contrib.auth import get_user_model
  state=self.create()
  other_tenant=fixture_bound(Tenant,name='Synthetic other office',slug='synthetic-other-import',sharing_domain=self.domain)
  TenantMembership.objects.create(user=self.user,tenant=other_tenant,role='redigerer')
  ctx=self.ctx|{'tenant_id':other_tenant.pk}
  second=jobs.create(**ctx,operation_id=str(uuid.uuid4()),content=package({'AKTØRER':[{'actor_source_id':'a','name':'Synthetic same source id'}]}),format='XLSX',branch='PACKAGE',settings_value=self.choices,target_tenant_id=other_tenant.pk)
  self.assertNotEqual(state['id'],second['id'])
  with self.assertRaisesMessage(jobs.DraftError,'JOB_NOT_FOUND'):jobs.read(job_id=state['id'],**ctx)
  other=get_user_model().objects.create_user(username='synthetic-other-import-reviewer')
  TenantMembership.objects.create(user=other,tenant=self.tenant,role='redigerer')
  SharingAgreementAcceptance.objects.create(user=other,tenant=self.tenant,agreement=self.agreement)
  with self.assertRaisesMessage(jobs.DraftError,'JOB_NOT_FOUND'):jobs.read(job_id=state['id'],user_id=other.pk,tenant_id=self.tenant.pk)
  self.assertEqual(jobs.list_jobs(user_id=other.pk,tenant_id=self.tenant.pk),[])
  assigned=self.command(state,{'kind':'SETTINGS','settings':self.choices|{'reviewer_id':other.pk}})
  self.assertEqual(jobs.read(job_id=state['id'],user_id=other.pk,tenant_id=self.tenant.pk)['revision'],assigned['revision'])

 def test_job_office_is_explicit_and_cannot_spoof_request_tenant(self):
  for target in (None,False,self.tenant.pk+999):
   with self.assertRaisesMessage(jobs.DraftError,'EXPLICIT_JOB_TENANT_REQUIRED'):self.create(target_tenant_id=target)
  self.assertEqual(ImportJob.objects.count(),0)
  self.assertEqual(self.create(target_tenant_id=self.tenant.pk)['id'],ImportJob.objects.get().pk)

 def test_shared_string_text_budget_prevents_logical_xlsx_amplification(self):
  # Real XLSX shared strings: one stored string can be referenced many times.
  data=package({'AKTØRER':[{'actor_source_id':'a','name':'Synthetic repeated value','description':'Synthetic repeated value','website':'Synthetic repeated value'}]});out=io.BytesIO()
  with zipfile.ZipFile(io.BytesIO(data))as old,zipfile.ZipFile(out,'w')as new:
   for name in old.namelist():
    content=old.read(name)
    if name=='xl/worksheets/sheet1.xml':
     import re
     content=re.sub(rb'<c r="([A-Z]+2)" t="inlineStr"><is><t>Synthetic repeated value</t></is></c>',rb'<c r="\1" t="s"><v>0</v></c>',content)
    new.writestr(name,content)
   new.writestr('xl/sharedStrings.xml','<sst xmlns="'+sources.NS['m']+'"><si><t>Synthetic repeated value</t></si></sst>')
  parsed=sources.inspect(out.getvalue(),'XLSX')
  self.assertEqual(parsed['sheets']['AKTØRER']['rows'][0]['values']['name'],'Synthetic repeated value')
  logical_bytes=sum(len(v.encode('utf-8')) for table in parsed['sheets'].values() for v in table['headers'])+sum(len(str(v).encode('utf-8')) for table in parsed['sheets'].values() for row in table['rows'] for v in row['values'].values())
  with patch.object(sources,'MAX_TEXT_BYTES',logical_bytes-1):
   with self.assertRaisesMessage(sources.SourceError,'SOURCE_TEXT_LIMIT'):sources.inspect(out.getvalue(),'XLSX')
