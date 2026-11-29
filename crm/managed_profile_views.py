"""No legacy permission fallback. Authenticated actor is bound server-side."""
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, ValidationError
from crm.sharing_tag_views import PrivateTagsView
from crm.services import managed_profiles as profiles, canonical_writer as core

class ManagedProfileView(PrivateTagsView):
    http_method_names=["get","put","head","options"]
    def context(self,request,tenant_id,entity_type=None,entity_id=None):
        ctx=super().context(request,tenant_id,entity_type,entity_id)
        try:profiles.enabled(ctx['sharing_domain_id'])
        except profiles.ManagedProfileError:raise NotFound()
        return ctx
    def handle_exception(self,error):
        if isinstance(error,(profiles.ManagedProfileError,core.CanonicalWriteError)):
            code=str(error)
            status=503 if code=='WRITE_OUTCOME_REQUIRES_READBACK' else 409 if code in ('STALE_REVISION','OPERATION_ALREADY_COMMITTED','NO_CHANGES','STALE_AUTHORIZATION_OR_REVISION') else 400 if code.startswith('INVALID_') or code=='GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED' else 403
            return Response({'code':code,'detail':'Endringen kunne ikke bekreftes. Utkastet er beholdt.'},status=status)
        return super().handle_exception(error)
    def get(self,request,tenant_id,entity_type,entity_id):
        return Response(profiles.read_profile(**self.context(request,tenant_id,entity_type,entity_id)))
    def put(self,request,tenant_id,entity_type,entity_id):
        ctx=self.context(request,tenant_id,entity_type,entity_id)
        keys={'revision','operation_id','values','note_patch','tag_patch','confirmed_public'}
        if not isinstance(request.data,dict) or set(request.data)!=keys:raise ValidationError({'code':'EXPLICIT_PROFILE_PAYLOAD_REQUIRED'})
        if type(request.data['confirmed_public']) is not bool:raise ValidationError({'code':'EXPLICIT_CONFIRMATION_REQUIRED'})
        return Response(profiles.write_profile(expected_revision=request.data['revision'],operation_id=request.data['operation_id'],values=request.data['values'],note_patch=request.data['note_patch'],tag_patch=request.data['tag_patch'],confirmed_public=request.data['confirmed_public'],**ctx))

class ManagedProfileListView(ManagedProfileView):
    http_method_names=["get","head","options"]
    def get(self,request,tenant_id,entity_type):
        ctx=self.context(request,tenant_id)
        kind=request.query_params.get('tag_kind');tag=request.query_params.get('tag_id')
        if tag is not None:
            try:tag=int(tag)
            except ValueError:raise ValidationError({'code':'INVALID_TAG_ID'})
        return Response(profiles.list_profiles(entity_type=entity_type,query=request.query_params.get('q',''),tag_kind=kind,tag_id=tag,**ctx))

class ManagedProfileReadBackView(ManagedProfileView):
    http_method_names=["post","options"]
    def post(self,request,tenant_id,entity_type,entity_id):
        ctx=self.context(request,tenant_id,entity_type,entity_id)
        if not isinstance(request.data,dict) or set(request.data)!={'operation_id','before_revision'}:raise ValidationError({'code':'EXPLICIT_OPERATION_RECEIPT_REQUIRED'})
        return Response(profiles.read_back(operation_id=request.data['operation_id'],before_revision=request.data['before_revision'],**ctx))
