"""7A private drafts only: explicit membership/agreement, durable CAS + read-back.

No CRM/profile/assignment/publication/provider writes. No legacy/superuser fallback.
"""
from contextlib import contextmanager
import copy
import hashlib
import json
import uuid
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection,transaction,DatabaseError,InterfaceError
from django.db.models import F, Q
from crm.models import (ImportJob, ImportFileSnapshot, ImportDraftState, ImportDraftRevision, ImportAnalysisRun,
                        Tenant, SharingDomain, TenantMembership)
from crm.services import sharing_access as access
from . import schema,sources,candidates,rules,storage

class DraftError(Exception):pass

def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def operation(value):
 try:return uuid.UUID(str(value))
 except (ValueError,TypeError,AttributeError):raise DraftError('INVALID_OPERATION_ID') from None

def enabled():
 if not all(getattr(settings,name) is True for name in ('IMPORT_V2_ENABLED','STRICT_TENANT_ACCESS_ENABLED','SHARING_ACCESS_ENABLED')):raise DraftError('IMPORT_V2_DISABLED')

@contextmanager
def boundary():
 enabled()
 if connection.vendor!='postgresql' or connection.in_atomic_block or not connection.get_autocommit():raise DraftError('OUTER_TRANSACTION_UNSUPPORTED')
 try:
  with transaction.atomic(durable=True):
   with connection.cursor() as cursor:
    cursor.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED');cursor.execute("SET LOCAL lock_timeout='2s'");cursor.execute("SET LOCAL statement_timeout='30s'")
   yield
 except (DatabaseError,InterfaceError):raise DraftError('WRITE_OUTCOME_REQUIRES_READBACK') from None

def authorize(*,user_id,tenant_id,reviewer_for_job=None):
 return _authorize_locked_scope(user_id=user_id, tenant_id=tenant_id, reviewer_for_job=reviewer_for_job, capability=access.Capability.MANAGE_IMPORT_DRAFT)

def _authorize_locked_scope(*, user_id, tenant_id, capability, reviewer_for_job=None):
 tenant=Tenant.objects.filter(pk=tenant_id).only('sharing_domain_id').first()
 if not tenant or not tenant.sharing_domain_id:raise DraftError('ACCESS_DENIED')
 domain=SharingDomain.objects.select_for_update().filter(pk=tenant.sharing_domain_id).first()
 if not domain:raise DraftError('ACCESS_DENIED')
 # The domain lock stabilizes the current revision before either user's row is locked.
 user_ids = {user_id}
 if reviewer_for_job is not None:
  reviewer_id = ImportDraftRevision.objects.filter(
   job_id=reviewer_for_job, job__tenant_id=tenant_id, job__workflow_version=2,
   job__v2_draft__sharing_domain=domain, revision=F('job__v2_draft__revision'),
  ).values_list('payload__settings__reviewer_id', flat=True).first()
  if type(reviewer_id) is int:
   user_ids.add(reviewer_id)
 locked_users = list(get_user_model().objects.select_for_update().filter(pk__in=user_ids).order_by('pk').values_list('pk', flat=True))
 if user_id not in locked_users:raise DraftError('ACCESS_DENIED')
 with connection.cursor() as cursor:cursor.execute('SELECT id FROM crm_tenant WHERE id=%s FOR SHARE',[tenant_id])
 list(TenantMembership.objects.select_for_update().filter(user_id__in=user_ids,tenant_id=tenant_id).order_by('user_id').values_list('pk',flat=True))
 decision=access.assess_access(user_id=user_id,tenant_id=tenant_id,sharing_domain_id=domain.pk,capability=capability)
 if not decision.allowed:raise DraftError('ACCESS_DENIED')
 return domain,decision

def validate_settings(value,*,tenant_id,domain):
 # Pass exact server tenant explicitly, never infer from reviewer or a global role.
 if not isinstance(value,dict) or set(value)!={'name','reviewer_id','phone_country','enrichment'}:raise DraftError('EXPLICIT_JOB_SETTINGS_REQUIRED')
 if not isinstance(value['name'],str) or not 1<=len(value['name'].strip())<=160:raise DraftError('JOB_NAME_REQUIRED')
 if type(value['reviewer_id']) is not int:raise DraftError('EXPLICIT_REVIEWER_REQUIRED')
 if value['enrichment'] not in schema.ENRICHMENT:raise DraftError('INVALID_ENRICHMENT')
 if not isinstance(value['phone_country'],str) or (value['phone_country'] and value['phone_country'] not in rules.SUPPORTED_REGIONS):raise DraftError('EXPLICIT_PHONE_COUNTRY_REQUIRED')
 if not access.assess_access(user_id=value['reviewer_id'],tenant_id=tenant_id,sharing_domain_id=domain.pk,capability=access.Capability.MANAGE_IMPORT_DRAFT).allowed:raise DraftError('REVIEWER_ACCESS_DENIED')
 return dict(value,name=value['name'].strip())

def _state(job_id,user_id,tenant_id):
 state=ImportDraftState.objects.select_for_update().select_related('job','source').filter(job_id=job_id,job__tenant_id=tenant_id,job__workflow_version=2).first()
 if not state:raise DraftError('JOB_NOT_FOUND')
 # Private working material: only creator or currently designated reviewer.
 last=ImportDraftRevision.objects.filter(job_id=job_id,revision=state.revision).first()
 if not last or user_id not in (state.job.created_by_id,last.payload['settings']['reviewer_id']):raise DraftError('JOB_NOT_FOUND')
 return state,last

def serialize(state,last):
 from .review_cards import source_summary
 payload=copy.deepcopy(last.payload)
 value={'id':state.job_id,'revision':state.revision,'operation_id':str(last.operation_id),'source_id':str(state.source_id),
  'source_availability':storage.verify(state.source),'source_version':state.source.version,'source_format':state.source.source['format'],
  'payload':payload,'summary':rules.summary(payload)|source_summary(payload),'workflow_version':2,'status':state.job.status}
 if settings.IMPORT_V2_REVIEW_ENABLED is True:
  value['review_started']=state.job.review_revisions.filter(candidate__task__run__draft=last).exists()
 return value

def _append(state,*,payload,operation_id,request_digest,user_id,agreement_id):
 state.revision+=1;state.save(update_fields=['revision'])
 return ImportDraftRevision.objects.create(job=state.job,source=state.source,revision=state.revision,operation_id=operation_id,request_digest=request_digest,actor_id=user_id,agreement_id=agreement_id,payload=payload)

def create(*,user_id,tenant_id,operation_id,content,format,branch,settings_value,target_tenant_id=None):
 enabled();op=operation(operation_id)
 if type(target_tenant_id) is not int or target_tenant_id!=tenant_id:raise DraftError("EXPLICIT_JOB_TENANT_REQUIRED")
 if not isinstance(content,bytes) or not content or len(content)>storage.MAX_FILE_BYTES:raise DraftError('IMPORT_FILE_SIZE')
 if branch not in ('PACKAGE','CUSTOM','CHECKIN'):raise DraftError('INVALID_SOURCE_BRANCH')
 source=sources.inspect(content,format)
 if format=='GOOGLE_SHEET':
  from .sheets import client_id
  if branch!=('PACKAGE' if source['contract']==schema.VERSION else 'CUSTOM'):raise DraftError('SHEETS_BRANCH_CHANGED')
 if branch=='PACKAGE':base=candidates.build(source,branch,{})
 else:base={'candidates':[],'source_problems':[],'mapping_complete':False}
 request_digest=digest(dict(content_sha256=hashlib.sha256(content).hexdigest(),format=format,branch=branch,settings=settings_value,target_tenant_id=target_tenant_id))
 with storage.storage_lock():
  with boundary():
   domain,decision=authorize(user_id=user_id,tenant_id=tenant_id)
   choices=validate_settings(settings_value,tenant_id=tenant_id,domain=domain)
   old=ImportDraftState.objects.filter(create_operation=op).first()
   if old:
    state,last=_state(old.job_id,user_id,tenant_id)
    if state.create_digest!=request_digest:raise DraftError('OPERATION_CONTENT_CONFLICT')
    return serialize(state,last)
   if format=='GOOGLE_SHEET' and not client_id():raise DraftError('GOOGLE_SHEETS_UNAVAILABLE')
   metadata={'format':format,'contract':source['contract'],'sheets':list(source['sheets']),'origin':'GOOGLE_SHEET' if format=='GOOGLE_SHEET' else 'USER_UPLOAD'}
   storage._validate_snapshot('ORIGINAL',content,metadata)
   job=ImportJob.objects.create(tenant_id=tenant_id,created_by_id=user_id,workflow_version=2,source_type=format,import_mode='COMBINED')
   key,checksum,size=storage._publish(content)
   file=ImportFileSnapshot.objects.create(job=job,created_by_id=user_id,kind='ORIGINAL',version=1,storage_key=key,sha256=checksum,size=size,source=metadata)
   state=ImportDraftState.objects.create(job=job,sharing_domain=domain,source=file,create_operation=op,create_digest=request_digest)
   payload=dict(settings=choices,branch=branch,mapping={},rules=[],**base)
   payload['selection']=rules.select(payload,{'scope':'ALL'})
   last=_append(state,payload=payload,operation_id=op,request_digest=request_digest,user_id=user_id,agreement_id=decision.agreement_id)
   return serialize(state,last)

def read(*,job_id,user_id,tenant_id):
 with storage.storage_lock(shared=True):
  with boundary():
   authorize(user_id=user_id,tenant_id=tenant_id);state,last=_state(job_id,user_id,tenant_id)
   return serialize(state,last)

def source_details(*,job_id,user_id,tenant_id):
 with storage.storage_lock(shared=True):
  with boundary():
   authorize(user_id=user_id,tenant_id=tenant_id);state,last=_state(job_id,user_id,tenant_id)
   source=_mapping_source(state)
   return {'contract':schema.contract(),'suggestions':candidates.mapping_suggestions(source),'sheets':{k:{'headers':v['headers'],'rows_count':len(v['rows']),'suggested_profile':candidates.suggested_profile(v)} for k,v in source['sheets'].items()}}

def _mapping_source(state):
    if state.source.availability != "READY" or storage.verify(state.source) != "READY":
        raise DraftError("IMPORT_FILE_UNAVAILABLE")
    return sources.inspect(storage.file_path(state.source.storage_key).read_bytes(), state.source.source["format"])


def _mapping_change(state, last, mapping, user_id):
    """Same job, same frozen file. Reuse only checks tied to an identical source basis."""
    from django.utils.crypto import salted_hmac
    from .review_basis import references
    from .review_cards import source_summary
    old = last.payload
    if old["branch"] == "PACKAGE":
        raise DraftError("PACKAGE_MAPPING_NOT_REQUIRED")
    questions = []
    base = candidates.build(_mapping_source(state), old["branch"], mapping, questions=questions)
    if not base["candidates"]:
        raise DraftError("ANALYSIS_NO_CANDIDATES")
    by_key = {row["key"]: row for row in old["candidates"]}
    stable = {row["key"] for row in base["candidates"] if by_key.get(row["key"]) == row}
    stable = {key for key in stable if stable.issuperset(references(by_key[key]))}
    same_set = len(stable) == len(by_key) == len(base["candidates"])
    retained, removed = [], []
    for rule in old["rules"]:
        if stable.issuperset(rule["target_keys"]) and (same_set or rule["field"] not in ("place_mode", "missing_place")):
            retained.append(rule)
        else:
            removed.append(rule["field"])
    excluded = old.get("excluded_candidate_keys", [])
    payload = {**old, **base, "mapping": mapping, "rules": retained}
    if excluded:
        payload["excluded_candidate_keys"] = [key for key in excluded if key in stable]
    selection = old["selection"]
    keep_selection = same_set or (selection["scope"] == "MANUAL" and stable.issuperset(selection["target_keys"]))
    if not keep_selection:
        payload["selection"] = rules.select(payload, {"scope":"ALL"})
    run = ImportAnalysisRun.objects.filter(draft=last).first()
    reviews = state.job.review_revisions.filter(candidate__task__run__draft=last)
    # A second tab can add a decision or an image without changing the draft revision.
    latest = reviews.order_by("-pk").values_list("pk", flat=True).first()
    latest_image = run.image_approvals.order_by("-pk").values_list("pk", flat=True).first() if run else None
    def counts(rows):
        return {kind: sum(row["type"] == kind for row in rows) for kind in schema.TYPES.values()}
    preview = {
        **source_summary(payload), "row_groups": questions,
        "groups_pending": any(q["key"] not in mapping[q["sheet"]].get("row_groups", {}) for q in questions),
        "correction": old["mapping_complete"], "unchanged": old["mapping"] == mapping,
        "before": counts(old["candidates"]), "counts": counts(base["candidates"]),
        "contacts": sum(len(row["contacts"]) for row in base["candidates"]),
        "retained_rules": len(retained), "removed_rules": sorted(set(removed)),
        "removed_exclusions": len(excluded) - len(payload.get("excluded_candidate_keys", [])),
        "new_selection": not keep_selection and selection["scope"] != "ALL",
        "reviewed": reviews.values("candidate_id").distinct().count(),
        "images": run.image_approvals.values("ordinal").distinct().count() if run else 0,
        "analyzed": run is not None,
    }
    basis = digest([state.job_id, state.revision, state.source.sha256, user_id, mapping, preview, latest, latest_image])
    preview["basis"] = salted_hmac("crm.import.mapping", basis, algorithm="sha256").hexdigest()
    return payload, preview


def preview_mapping(*, job_id, user_id, tenant_id, expected_revision, mapping):
    with storage.storage_lock(shared=True):
        with boundary():
            authorize(user_id=user_id, tenant_id=tenant_id)
            state, last = _state(job_id, user_id, tenant_id)
            if state.job.status != "DRAFT":
                raise DraftError("JOB_CLOSED")
            if type(expected_revision) is not int or state.revision != expected_revision:
                raise DraftError("STALE_REVISION")
            return _mapping_change(state, last, mapping, user_id)[1]


def mapping_column(*, job_id, user_id, tenant_id, sheet, column):
    """Load only the requested column when resolving ownership by row."""
    with storage.storage_lock(shared=True):
        with boundary():
            authorize(user_id=user_id, tenant_id=tenant_id)
            state, last = _state(job_id, user_id, tenant_id)
            if state.job.status != "DRAFT" or last.payload["branch"] == "PACKAGE":
                raise DraftError("INVALID_MAPPING_COLUMN")
            tables = _mapping_source(state)["sheets"]
            if not isinstance(sheet, str) or sheet not in tables or column not in tables[sheet]["headers"]:
                raise DraftError("INVALID_MAPPING_COLUMN")
            return {"values": candidates.column_values(tables[sheet], column)}


def update(*,job_id,user_id,tenant_id,expected_revision,operation_id,action):
 op=operation(operation_id)
 if type(expected_revision) is not int or expected_revision<1 or not isinstance(action,dict):raise DraftError('INVALID_DRAFT_COMMAND')
 request_digest=digest(dict(expected_revision=expected_revision,action=action))
 with storage.storage_lock(shared=True):
  with boundary():
   domain,decision=authorize(user_id=user_id,tenant_id=tenant_id);state,last=_state(job_id,user_id,tenant_id)
   old=ImportDraftRevision.objects.filter(job_id=job_id,operation_id=op).first()
   if old:
    if old.actor_id!=user_id or old.request_digest!=request_digest:raise DraftError('OPERATION_CONTENT_CONFLICT')
    return serialize(state,last)|{'ack_revision':old.revision}
   if state.job.status!='DRAFT':raise DraftError('JOB_CLOSED')
   if state.revision!=expected_revision:raise DraftError('STALE_REVISION')
   if state.source.availability!='READY' or storage.verify(state.source)!='READY':raise DraftError('IMPORT_FILE_UNAVAILABLE')
   payload=copy.deepcopy(last.payload);kind=action.get('kind')
   new_analysis=(kind=='SETTINGS' and set(action)=={'kind','settings','new_analysis'} and action['new_analysis'] is True)
   if kind in ('SETTINGS','MAPPING','RULE','SELECT','SET_EXCLUSIONS') and not new_analysis:
    if state.job.review_revisions.filter(candidate__task__run__draft=last).exists():
     raise DraftError('REVIEW_IN_PROGRESS')
   if kind=='SETTINGS' and (set(action)=={'kind','settings'} or new_analysis):
    payload['settings']=validate_settings(action['settings'],tenant_id=tenant_id,domain=domain)
   elif kind=='MAPPING' and set(action)=={'kind','mapping'}:
    payload,preview=_mapping_change(state,last,action['mapping'],user_id)
    if preview['correction']:raise DraftError('MAPPING_PREVIEW_REQUIRED')
   elif kind=='REMAP' and set(action)=={'kind','mapping','basis'}:
    payload,preview=_mapping_change(state,last,action['mapping'],user_id)
    if not preview['correction'] or preview['unchanged'] or any(not item.get('profile_type') for item in action['mapping'].values()):
     raise DraftError('MAPPING_PREVIEW_REQUIRED')
    if action['basis']!=preview['basis']:raise DraftError('MAPPING_PREVIEW_CHANGED')
   elif kind=='SELECT' and set(action)=={'kind','selection'}:payload['selection']=rules.select(payload,action['selection'])
   elif kind=='RULE' and set(action)=={'kind','field','mode','value'}:rules.set_rule(
    payload,ctx=dict(user_id=user_id,tenant_id=tenant_id,sharing_domain_id=domain.pk),
    agreement_id=decision.agreement_id,**{k:action[k] for k in ('field','mode','value')})
   elif kind=='SET_EXCLUSIONS' and set(action)=={'kind','keys'} and settings.IMPORT_V2_DASHBOARD_ENABLED is True:
    keys=action['keys'];known={c['key'] for c in payload['candidates']}
    if not isinstance(keys,list) or any(not isinstance(key,str) for key in keys) or len(keys)!=len(set(keys)) or not set(keys)<=known:
     raise DraftError('INVALID_CANDIDATE_EXCLUSIONS')
    excluded=set(keys)
    payload['excluded_candidate_keys']=[c['key'] for c in payload['candidates'] if c['key'] in excluded]
   else:raise DraftError('UNSUPPORTED_DRAFT_ACTION')
   if kind in ('MAPPING','REMAP') and preview['groups_pending']:raise DraftError('ROW_GROUP_REQUIRED')
   last=_append(state,payload=payload,operation_id=op,request_digest=request_digest,user_id=user_id,agreement_id=decision.agreement_id)
   return serialize(state,last)

def read_back(*,job_id,user_id,tenant_id,operation_id):
 op=operation(operation_id)
 with storage.storage_lock(shared=True):
  with boundary():
   authorize(user_id=user_id,tenant_id=tenant_id);state,last=_state(job_id,user_id,tenant_id)
   receipt=ImportDraftRevision.objects.filter(job_id=job_id,operation_id=op,actor_id=user_id).first()
   return {'committed':bool(receipt),'operation_id':str(op),'ack_revision':receipt.revision if receipt else None,'current_revision':state.revision,'current':bool(receipt and receipt.revision==state.revision)}

def list_jobs(*, user_id, tenant_id):
 with boundary():
  domain,_=authorize(user_id=user_id,tenant_id=tenant_id)
  from .retention import notice_deadlines
  deadlines=notice_deadlines(user_id,tenant_id)
  drafts=list(ImportDraftRevision.objects.filter(
   Q(job__created_by_id=user_id)|Q(payload__settings__reviewer_id=user_id),
   job__tenant_id=tenant_id,job__v2_draft__sharing_domain=domain,revision=F('job__v2_draft__revision'),
  ).order_by('-job__updated_at','-job_id').values('job_id','job__status','job__created_by_id','revision','payload__settings__name','job__v2_draft__source__availability')[:200])
  by_job={draft['job_id']:draft for draft in drafts}
  for item in ImportDraftRevision.objects.filter(job_id__in=set(deadlines)-by_job.keys(),job__created_by_id=user_id,
    job__tenant_id=tenant_id,job__v2_draft__sharing_domain=domain,revision=F('job__v2_draft__revision')
  ).values('job_id','job__status','job__created_by_id','revision','payload__settings__name','job__v2_draft__source__availability'):
   drafts.insert(0,item)
   by_job[item['job_id']]=item
  states={}
  if settings.IMPORT_V2_DASHBOARD_ENABLED is True:
   latest=ImportAnalysisRun.objects.filter(draft__job_id__in=by_job,analysis_version__gte=5).order_by(
    'draft__job_id','-draft__revision',
   ).distinct('draft__job_id').values('draft__job_id','draft__revision','stop_code')
   for run in latest:
    job_id=run['draft__job_id']
    draft=by_job[job_id]
    if run['draft__revision']!=draft['revision']:status='STALE'
    elif draft['job__v2_draft__source__availability']!='READY':status='SOURCE_UNAVAILABLE'
    else:status=run['stop_code'] or 'ANALYSIS_RECORDED'
    states[job_id]=status
  # Job history reports recording, not verified results. Opening the individual
  # job uses analysis.status for scope, current progress and terminal file proof.
  return [dict(id=d['job_id'],is_owner=d['job__created_by_id']==user_id,delete_after=deadlines.get(d['job_id']),name=d['payload__settings__name'],revision=d['revision'],status=d['job__status'] if d['job__status'] != 'DRAFT' else states.get(d['job_id'],'DRAFT'))
          for d in drafts]
