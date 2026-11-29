"""Opt-in synthetic API/PG16 benchmark; no live data, real provider or remote Borg.

Reuse the tested in-process safety ledger/anchor, real Pillow/immutable files and
actual API approve/complete/state. Counts represent independently selected images;
only each selected image is processed. Output contains only aggregate durations.
"""
import os,json,math,statistics,time
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django;django.setup()
from django.db import connection
from crm.models import Organization,ImportJob
if os.getenv('IMAGE_CONFIRMATION_BENCHMARK')!='synthetic-only' or connection.settings_dict['HOST']!='127.0.0.1' or connection.settings_dict['NAME'] not in {'kn_7_image_perf','kn_7_image_perf_bulk'}:raise RuntimeError('Requires isolated local kn_7_image_perf.')
if Organization.objects.exists()or ImportJob.objects.exists():raise RuntimeError('Empty isolated database required; never reset.')
from crm import test_editor_image_publication as fixtures
from image_safety.timing import capture

def stats(values):
 ordered=sorted(values);return dict(samples=len(ordered),median_ms=round(statistics.median(ordered),3),p95_ms=round(ordered[max(0,math.ceil(len(ordered)*.95)-1)],3) if len(ordered)>=20 else None)

def run():
 scenario=os.getenv("IMAGE_CONFIRMATION_BENCHMARK_SCENARIO","bulk")
 if scenario not in {"bulk","replacement_history"}:raise RuntimeError("Unsupported synthetic scenario")
 f=fixtures.EditorPublicationTests('test_real_upload_approval_publication_replacement_fallback_and_history')
 from django.test import override_settings
 public_settings=override_settings(**fixtures.EditorPublicationTests._overridden_settings);public_settings.enable()
 f._pre_setup();f.setUp();results=[];revision=0
 try:
  for count in (1,10,50,100):
   durations={'preparation':[],'durable_approval_api':[],'public_completion_api':[],'editor_state_api':[],'perceived_confirmation_api_chain':[]};spans={}
   for index in range(count):
    if scenario=='bulk':
     f.target=Organization.objects.create(tenant=f.tenant,name='Synthetic image benchmark',is_published=True)
     f.root=f'/api/tenants/{f.tenant.pk}/organizations/{f.target.pk}/images/';revision=0
    start=time.perf_counter();ref=f.upload(color=(index%255,73,104));durations['preparation'].append((time.perf_counter()-start)*1000)
    chain=time.perf_counter()
    with capture()as records:
     start=time.perf_counter();revision=f.approve(ref,revision);durations['durable_approval_api'].append((time.perf_counter()-start)*1000)
     start=time.perf_counter();response=f.client.post(f.root+'complete/',{'expected_revision':revision,'confirmed':True},format='json');f.assertEqual(response.status_code,200,response.data);durations['public_completion_api'].append((time.perf_counter()-start)*1000)
     start=time.perf_counter();response=f.client.get(f.root+'state/');f.assertEqual(response.status_code,200,response.data);durations['editor_state_api'].append((time.perf_counter()-start)*1000)
    durations['perceived_confirmation_api_chain'].append((time.perf_counter()-chain)*1000)
    for record in records:spans.setdefault(record['span'],[]).append(record['duration_ms'])
   results.append(dict(selected_images=count,candidate_count=count,timings={k:stats(v)for k,v in durations.items()},spans={k:stats(v)for k,v in spans.items()}))
  print(json.dumps(dict(synthetic_only=True,scenario=scenario,environment='local Python3.12 PostgreSQL16 Pillow real immutable storage; in-process safety anchor, no SSH/Borg latency',browser_total_measured=False,batches=results),indent=2))
 finally:
  f.doCleanups();public_settings.disable()
  # No _post_teardown/flush: benchmark synthetic evidence DB remains for inspection.
  connection.close()

run()
