"""Reproducible isolated PG16 + ALL import files/reference-chain restore.

Synthetic local database only. Uses existing local postgres:16 image, no network,
no live restore/prune. It verifies a dump+file bundle, not an off-server Borg run.
"""
import hashlib,json,os,subprocess,tempfile,uuid
from shutil import copyfile
from pathlib import Path
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django;django.setup()
from django.conf import settings
from django.db import connection
from crm.services.import_v2 import storage
from ops.backup.import_files import verify_chain

name=connection.settings_dict['NAME']
if os.getenv('IMPORT_V2_RESTORE_TEST')!='synthetic-only' or connection.settings_dict['HOST']!='127.0.0.1' or name not in {'kn_7_e2e','kn_7_e2e_r2','kn_7_e2e_r3','kn_7b_live_final','kn_7b_integrated','kn_7c_browser'}:raise RuntimeError('Requires explicit isolated local synthetic database.')
SOURCE_CONTAINER='kn-6b-pg16'

def run(args,**kw):
 result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**kw)
 if result.returncode:
  diagnostic=Path('/private/tmp/kn7-isolated-restore-command.err');diagnostic.write_bytes(result.stderr);diagnostic.chmod(0o600)
  raise RuntimeError('Isolated command failed; private diagnostic saved')
 return result.stdout

def sql(container,dbname,query):return run(['docker','exec',container,'psql','-U','crm' if container==SOURCE_CONTAINER else 'postgres','-d',dbname,'-At','-c',query]).decode().strip()

query="""SELECT json_build_object(
 'jobs',(SELECT count(*) FROM crm_importjob WHERE workflow_version=2),
 'files',(SELECT coalesce(json_agg(json_build_object('storage_key',storage_key,'manifest_version',manifest_version,'sha256',sha256,'size',size,'availability',availability)), '[]'::json) FROM crm_importfilesnapshot),
 'drafts',(SELECT count(*) FROM crm_importdraftstate),
 'revisions',(SELECT count(*) FROM crm_importdraftrevision),
 'broken_chains',(SELECT count(*) FROM crm_importdraftstate s WHERE s.revision<>(SELECT count(*) FROM crm_importdraftrevision r WHERE r.job_id=s.job_id) OR NOT EXISTS(SELECT 1 FROM crm_importdraftrevision r WHERE r.job_id=s.job_id AND r.source_id=s.source_id AND r.revision=s.revision)),
 'legacy_decisions',(SELECT count(*) FROM crm_importdecision),
 'legacy_receipts',(SELECT count(*) FROM crm_importcommitlog),
 'reports',(SELECT count(*) FROM crm_importfilesnapshot WHERE kind='REPORT'))"""

analysis_query = """
SELECT json_build_object(
 'runs', (SELECT count(*) FROM crm_importanalysisrun),
 'tasks', (SELECT count(*) FROM crm_importanalysistask),
 'attempts', (SELECT count(*) FROM crm_importanalysisattempt),
 'successful', (SELECT count(*) FROM crm_importanalysisattempt WHERE outcome = 'SUCCEEDED'),
 'active', (SELECT count(*) FROM crm_importanalysisattempt WHERE outcome = 'LEASED'),
 'broken_chains', (SELECT count(*)
    FROM crm_importanalysisrun r
    JOIN crm_importdraftrevision d ON d.id = r.draft_id
    JOIN crm_importfilesnapshot f ON f.id = d.source_id
    WHERE d.job_id <> f.job_id) +
 (SELECT count(*) FROM crm_importanalysistask t
    WHERE t.attempt_count <> (SELECT count(*) FROM crm_importanalysisattempt a WHERE a.task_id = t.id)
       OR (t.status = 'LEASED') <> EXISTS (
            SELECT 1 FROM crm_importanalysisattempt a WHERE a.task_id = t.id
            AND a.outcome = 'LEASED' AND a.number = t.attempt_count AND a.lease_until = t.due_at)
       OR (t.status = 'SUCCEEDED') <> EXISTS (
            SELECT 1 FROM crm_importanalysisattempt a WHERE a.task_id = t.id AND a.outcome = 'SUCCEEDED'))
)
"""
restore_review = name == 'kn_7c_browser'
restore_integrated = name == 'kn_7b_integrated' or restore_review
restore_analysis = name == 'kn_7b_live_final' or restore_integrated

integrated_query = """
SELECT json_build_object(
 'results',(SELECT count(*) FROM crm_importanalysisresult),
 'review_results',(SELECT count(*) FROM crm_importanalysisresult r JOIN crm_importanalysistask t ON t.id=r.task_id WHERE t.kind='REVIEW_PREP'),
 'preparations',(SELECT count(*) FROM crm_importimagepreparation),
 'approvals',(SELECT count(*) FROM crm_importpreparedimageapproval),
 'sources',(SELECT coalesce(json_agg(row ORDER BY row->>'key'), '[]'::json) FROM (
   SELECT json_build_object('key',a.private_storage_key,'sha',a.checksum_sha256,'size',a.file_size_bytes,'kind','original') row
   FROM crm_imageasset a WHERE a.id IN (SELECT asset_id FROM crm_importimagepreparation)
   UNION ALL
   SELECT json_build_object('key',i.artifact_storage_key,'sha',i.checksum_sha256,'size',i.file_size_bytes,'kind','rendition') row
   FROM crm_imagerendition i WHERE i.rendition_set_id IN (SELECT rendition_set_id FROM crm_importimagepreparation)
 ) assets),
 'broken_chains', (SELECT count(*) FROM crm_importanalysisresult r JOIN crm_importanalysistask t ON t.id=r.task_id
   JOIN crm_importanalysisrun a ON a.id=t.run_id WHERE r.ordinal>=a.candidate_count OR t.status<>'SUCCEEDED')
 + (SELECT count(*) FROM crm_importpreparedimageapproval a JOIN crm_importimagepreparation p ON p.id=a.preparation_id
   WHERE p.ordinal<>a.ordinal OR p.run_id<>a.run_id))
"""

review_query = """
SELECT json_build_object(
 'review_revisions', (SELECT count(*) FROM crm_importreviewrevision),
 'approved', (SELECT count(*) FROM crm_importreviewrevision WHERE status='APPROVED'),
 'broken_chains', (SELECT count(*) FROM crm_importreviewrevision v
   JOIN crm_importanalysisresult r ON r.id=v.candidate_id
   JOIN crm_importanalysistask t ON t.id=r.task_id
   JOIN crm_importanalysisrun a ON a.id=t.run_id
   JOIN crm_importdraftrevision d ON d.id=a.draft_id
   JOIN crm_importfilesnapshot f ON f.id=d.source_id
   WHERE v.job_id<>d.job_id OR f.job_id<>d.job_id OR a.agreement_id<>v.agreement_id
      OR t.kind<>'REVIEW_PREP' OR t.status<>'SUCCEEDED'
      OR (d.payload->'settings'->>'reviewer_id')<>v.reviewer_id::text))
"""


def verify_image_bundle(rows, bundle, *, frozen=False):
 for row in rows:
  key=Path(row['key'])
  if key.is_absolute() or '..' in key.parts:raise RuntimeError('Invalid immutable image key')
  base=Path(settings.IMAGE_ORIGINALS_ROOT if row['kind']=='original' else settings.IMAGE_RENDITIONS_ROOT)
  target=bundle/row['kind']/key
  if not frozen:
   target.parent.mkdir(parents=True,mode=0o700,exist_ok=True)
   copyfile(base/key,target)
   target.chmod(0o600)
  with target.open('rb') as image:
   if hashlib.file_digest(image,'sha256').hexdigest()!=row['sha'] or target.stat().st_size!=row['size']:
    raise RuntimeError('Restored private image differs from immutable manifest')
 return len(rows)


with tempfile.TemporaryDirectory(prefix='kn7-isolated-restore-',dir='/private/tmp')as directory:
 folder=Path(directory);bundle=folder/'private-import';bundle.mkdir(mode=0o700)
 with storage.storage_lock(shared=True):
  before=json.loads(sql(SOURCE_CONTAINER,name,query))
  if not before['jobs'] or before['broken_chains']:raise RuntimeError('Synthetic draft chain required')
  if restore_analysis:
   analysis_before = json.loads(sql(SOURCE_CONTAINER, name, analysis_query))
   if (not restore_review and not analysis_before['active']) or not analysis_before['successful'] or analysis_before['broken_chains']:
    raise RuntimeError('Requires a coherent analysis fixture with an active lease and a committed result.')
  if restore_integrated:
   integrated_before=json.loads(sql(SOURCE_CONTAINER,name,integrated_query))
   if integrated_before['broken_chains'] or not all(integrated_before[key] for key in ('results','review_results','preparations','approvals','sources')):
    raise RuntimeError('Expected the complete synthetic analysis and private image chain')
   verify_image_bundle(integrated_before['sources'],folder/'private-images')
  if restore_review:
   review_before=json.loads(sql(SOURCE_CONTAINER,name,review_query))
   if not review_before['approved'] or review_before['broken_chains']:
    raise RuntimeError('Expected a synthetic approved review chain')
  dump=run(['docker','exec',SOURCE_CONTAINER,'pg_dump','-U','crm','-d',name,'-Fc','--no-owner','--no-acl'])
  for item in before['files']:
   if item['availability']=='DELETED':continue
   source=storage.file_path(item['storage_key']);target=bundle/item['storage_key'];target.parent.mkdir(mode=0o700,exist_ok=True);target.write_bytes(source.read_bytes());target.chmod(0o600)
 # Frozen immutable bundle is independent of future source writes after the lock.
 verify_chain(bundle,before['files'])
 container='kn7-import-restore-'+uuid.uuid4().hex[:12]
 try:
  run(['docker','run','-d','--pull=never','--network','none','--name',container,'-e','POSTGRES_PASSWORD=synthetic-isolated-only','-e','POSTGRES_DB=restore_import','postgres:16'])
  import time
  for attempt in range(60):
   ready=subprocess.run(['docker','exec',container,'pg_isready','-h','127.0.0.1','-U','postgres','-d','restore_import'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   if ready.returncode==0:break
   time.sleep(.25)
  else:raise RuntimeError('Isolated PG16 not ready')
  run(['docker','exec','-i',container,'pg_restore','-U','postgres','-d','restore_import','--no-owner','--no-acl','--exit-on-error'],input=dump)
  after=json.loads(sql(container,'restore_import',query))
  if before!=after:raise RuntimeError('Restored import chain differs')
  verified=verify_chain(bundle,after['files'])
  analysis_evidence = {}
  if restore_analysis:
   analysis_after = json.loads(sql(container, 'restore_import', analysis_query))
   if analysis_before != analysis_after:
    raise RuntimeError('Restored analysis chain differs')
   foreign_leases = int(sql(container, 'restore_import', '''
    SELECT count(*) FROM crm_importanalysisattempt
    WHERE outcome = 'LEASED' AND database_identity <>
      (SELECT 'postgresql:' || system_identifier || ':' || current_database() FROM pg_control_system())
   '''))
   if foreign_leases != analysis_after['active']:
    raise RuntimeError('A restored lease is bound to the restore database.')
   analysis_evidence = {'analysis':analysis_after, 'foreign_active_leases':foreign_leases, 'worker_started_in_restore':False}
  if restore_integrated:
   integrated_after=json.loads(sql(container,'restore_import',integrated_query))
   if integrated_before!=integrated_after:raise RuntimeError('Restored private image or analysis chain differs')
   images=verify_image_bundle(integrated_after.pop('sources'),folder/'private-images',frozen=True)
   analysis_evidence['integrated']=integrated_after|{'image_files_verified':images,'provider_transient_included':False}
  if restore_review:
   review_after=json.loads(sql(container,'restore_import',review_query))
   if review_before!=review_after:
    raise RuntimeError('Restored review decisions differ')
   analysis_evidence['review']=review_after
  # Every restored DB table/column row is compared, not only selected counts.
  tables=sql(SOURCE_CONTAINER,name,"SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename").splitlines()
  for table in tables:
   q='SELECT coalesce(jsonb_agg(x ORDER BY x::text),\'[]\'::jsonb)::text FROM (SELECT to_jsonb(t) x FROM "'+table+'" t) a'
   if sql(SOURCE_CONTAINER,name,q)!=sql(container,'restore_import',q):raise RuntimeError('Restored table differs')
  # Deliberate corruption must close the verifier gate.
  sample=next(i for i in after['files']if i['availability']=='READY');path=bundle/sample['storage_key'];path.write_bytes(b'synthetic corruption')
  try:verify_chain(bundle,after['files'])
  except ValueError:corruption_denied=True
  else:raise RuntimeError('Corrupt file was accepted')
  print(json.dumps({'synthetic_only':True,'postgres':16,'network':'none','tables_equal':len(tables),'jobs':before['jobs'],'drafts':before['drafts'],'revisions':before['revisions'],'reports':before['reports'],'files':verified,'broken_chains':0,'corruption_denied':corruption_denied,'future_review_commit_receipts':'not implemented in7A; not claimed verified','borg_offserver':'not executed; separate activation gate'} | analysis_evidence))
 finally:run(['docker','rm','-fv',container])
