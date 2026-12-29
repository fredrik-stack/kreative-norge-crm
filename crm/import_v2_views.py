"""Versioned private 7A actions. All actor/tenant/domain authority is server bound."""
from django.conf import settings
from phonenumbers import country_code_for_region
from django.http import HttpResponse
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import NotFound,ValidationError
from crm.models import TenantMembership
from crm.services.import_v2 import jobs,sources,schema,storage,sheets
from crm.services import sharing_access as access


class DraftView(APIView):
 permission_classes=[IsAuthenticated]
 def finalize_response(self,request,response,*args,**kwargs):
  response=super().finalize_response(request,response,*args,**kwargs);response['Cache-Control']='private, no-store, max-age=0';response['Pragma']='no-cache';return response
 def ctx(self,request,tenant_id):
  if settings.IMPORT_V2_ENABLED is not True:raise NotFound()
  return dict(user_id=request.user.pk,tenant_id=tenant_id)
 def handle_exception(self,error):
  if isinstance(error,(jobs.DraftError,sources.SourceError,storage.StorageError)):
   code=str(error)
   status=404 if code in ('JOB_NOT_FOUND','IMPORT_V2_DISABLED') else 403 if code.endswith('ACCESS_DENIED') else 409 if code in ('STALE_REVISION','OPERATION_CONTENT_CONFLICT') else 503 if 'READBACK' in code or 'UNAVAILABLE' in code or 'STORAGE' in code else 400
   details = {'source_error':error.detail} if isinstance(error,sources.SourceError) and error.detail else {}
   return Response({'code':code,**details},status=status)
  return super().handle_exception(error)
 def data(self,request,keys):
  if not isinstance(request.data,dict) or set(request.data)!=set(keys):raise ValidationError({'code':'EXPLICIT_DRAFT_COMMAND_REQUIRED'})
  return request.data

class DraftContextView(DraftView):
 def get(self,request,tenant_id):
  if settings.IMPORT_V2_ENABLED is not True:return Response({'enabled':False})
  ctx=self.ctx(request,tenant_id)
  with jobs.boundary():
   domain,decision=jobs.authorize(**ctx)
   reviewers=[]
   for membership in TenantMembership.objects.filter(tenant_id=tenant_id,is_active=True,user__is_active=True).select_related('user').order_by('user_id'):
    if access.assess_access(user_id=membership.user_id,tenant_id=tenant_id,sharing_domain_id=domain.pk,capability=access.Capability.MANAGE_IMPORT_DRAFT).allowed:reviewers.append({'id':membership.user_id,'name':membership.user.get_full_name() or membership.user.username})
   return Response({'enabled':True,'google_client_id':sheets.client_id(),'contract':schema.contract(),'reviewers':reviewers,'countries':sorted(jobs.rules.SUPPORTED_REGIONS),
                    'calling_codes':{r:country_code_for_region(r) for r in jobs.rules.SUPPORTED_REGIONS},
                    'analysis_available':settings.IMPORT_V2_ANALYSIS_ENABLED is True,'analysis_dashboard':settings.IMPORT_V2_DASHBOARD_ENABLED is True,'review_available':settings.IMPORT_V2_REVIEW_ENABLED is True and settings.IMPORT_V2_DASHBOARD_ENABLED is True})

class DraftListView(DraftView):
 def get(self,request,tenant_id):return Response({'jobs':jobs.list_jobs(**self.ctx(request,tenant_id))})
 def post(self,request,tenant_id):
  ctx=self.ctx(request,tenant_id)
  if set(request.data)!={'operation_id','file','format','branch','settings','target_tenant_id'}:raise ValidationError({'code':'EXPLICIT_SOURCE_REQUIRED'})
  import json
  try:
   settings_value=json.loads(request.data['settings'])
   target_tenant_id=int(request.data['target_tenant_id'])
  except (ValueError,TypeError):raise ValidationError({'code':'INVALID_SETTINGS'}) from None
  file=request.FILES.get('file')
  if not file or file.size>storage.MAX_FILE_BYTES:raise ValidationError({'code':'IMPORT_FILE_SIZE'})
  return Response(jobs.create(**ctx,operation_id=request.data['operation_id'],content=file.read(storage.MAX_FILE_BYTES+1),format=request.data['format'],branch=request.data['branch'],settings_value=settings_value,target_tenant_id=target_tenant_id),status=201)

def _explicit_profiles(mapping):
 """Preserve existing drafts for reading, require profile types on new HTTP submissions."""
 if not isinstance(mapping,dict) or not mapping or any(
  not isinstance(value,dict) or value.get('profile_type') not in ('actor','person','mixed')
  for value in mapping.values()
 ):
  raise ValidationError({'code':'PROFILE_TYPE_REQUIRED'})
 if any(value['profile_type']=='mixed' and type(value.get('link_rows')) is not bool for value in mapping.values()):
  raise ValidationError({'code':'ROW_MEANING_REQUIRED'})


class DraftDetailView(DraftView):
 def get(self,request,tenant_id,job_id):return Response(jobs.read(job_id=job_id,**self.ctx(request,tenant_id)))
 def put(self,request,tenant_id,job_id):
  data=self.data(request,('operation_id','expected_revision','action'))
  action=data['action']
  if isinstance(action,dict) and action.get('kind') in ('MAPPING','REMAP'):
   _explicit_profiles(action.get('mapping'))
  return Response(jobs.update(job_id=job_id,**data,**self.ctx(request,tenant_id)))

class DraftSourceView(DraftView):
 def post(self,request,tenant_id,job_id):
  if isinstance(request.data,dict) and set(request.data)=={'sheet','column'}:
   return Response(jobs.mapping_column(job_id=job_id,**request.data,**self.ctx(request,tenant_id)))
  data=self.data(request,('expected_revision','mapping'))
  _explicit_profiles(data['mapping'])
  return Response(jobs.preview_mapping(job_id=job_id,**data,**self.ctx(request,tenant_id)))

 def get(self,request,tenant_id,job_id):return Response(jobs.source_details(job_id=job_id,**self.ctx(request,tenant_id)))

class DraftReadBackView(DraftView):
 def post(self,request,tenant_id,job_id):return Response(jobs.read_back(job_id=job_id,**self.data(request,('operation_id',)),**self.ctx(request,tenant_id)))

class DraftCreateReadBackView(DraftView):
 def post(self,request,tenant_id):
  ctx=self.ctx(request,tenant_id);op=jobs.operation(self.data(request,('operation_id',))['operation_id'])
  with storage.storage_lock(shared=True):
   with jobs.boundary():
    jobs.authorize(**ctx)
    state=jobs.ImportDraftState.objects.filter(create_operation=op,job__created_by_id=request.user.pk,job__tenant_id=tenant_id).first()
    if not state:return Response({'committed':False})
    state,last=jobs._state(state.job_id,**ctx)
    return Response({'committed':True,'job':jobs.serialize(state,last)})

class DraftDownloadView(DraftView):
 def get(self,request,tenant_id,artifact):
  with jobs.boundary():jobs.authorize(**self.ctx(request,tenant_id))
  if artifact=='template':content=sources.template();mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';name='KN_IMPORT_1.xlsx'
  elif artifact=='prompt':content=schema.ai_prompt().encode();mime='text/plain; charset=utf-8';name='KN_IMPORT_1_prompt.txt'
  else:raise NotFound()
  response=HttpResponse(content,content_type=mime);response['Content-Disposition']='attachment; filename="'+name+'"';return response


class RetentionActionView(DraftView):
    def post(self,request,tenant_id,job_id):
        from crm.services.import_v2 import retention
        command = self.data(request,('expected_revision','action'))
        return Response(retention.action(job_id=job_id,**command,**self.ctx(request,tenant_id)))
