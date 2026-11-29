"""Explicit typed tag endpoints. No legacy permission fallback or activation."""
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import NotFound,PermissionDenied,ValidationError
from crm.models import Tenant,SharingDomainAuthority,SharedEditorialTag
from crm.services import shared_editorial_tags as tags
from crm.services import sharing_access as access


def authority_for(tenant_id):
    tenant=Tenant.objects.only('id','sharing_domain_id').filter(pk=tenant_id).first()
    if not tenant:raise NotFound()
    domain=tenant.sharing_domain_id
    managed=domain is not None and SharingDomainAuthority.objects.filter(sharing_domain_id=domain).exists()
    enabled=managed and all(getattr(settings,n) is True for n in ('STRICT_TENANT_ACCESS_ENABLED','SHARING_ACCESS_ENABLED','SHARED_EDITORIAL_TAGS_ENABLED'))
    return domain,managed,enabled


class PrivateTagsView(APIView):
    permission_classes=[IsAuthenticated]
    def finalize_response(self,request,response,*args,**kwargs):
        response=super().finalize_response(request,response,*args,**kwargs)
        response['Cache-Control']='private, no-store, max-age=0';response['Pragma']='no-cache'
        return response
    def handle_exception(self,error):
        if isinstance(error,tags.SharedTagError):
            code=str(error)
            status=503 if code in ('WRITE_OUTCOME_REQUIRES_READBACK','OUTER_TRANSACTION_UNSUPPORTED') else 409 if code in ('STALE_REVISION','NO_CHANGES','LEGACY_TAG_STATE_REQUIRES_CUTOVER','STALE_AUTHORIZATION','OPERATION_ALREADY_COMMITTED') else 400 if code in ('INVALID_NAME','INVALID_NAMES','INVALID_TAGS','INVALID_FIELDS','INVALID_REVISION','INVALID_OPERATION_ID') else 403
            return Response({'code':code,'detail':'Taggendringen kunne ikke bekreftes. Behold utkastet og les gjeldende status.'},status=status)
        return super().handle_exception(error)
    def context(self,request,tenant_id,entity_type=None,entity_id=None):
        domain,managed,enabled=authority_for(tenant_id)
        if not enabled:raise NotFound()
        ctx={'user_id':request.user.pk,'tenant_id':tenant_id,'sharing_domain_id':domain}
        if entity_type is not None:
            if entity_type not in tags.CASES:raise NotFound()
            _,assignments,_,field=tags.CASES[entity_type]
            assignment=assignments.objects.filter(tenant_id=tenant_id,**{field:entity_id}).values_list('pk',flat=True).first()
            if assignment is None:raise PermissionDenied()
            ctx.update(entity_type=entity_type,entity_id=entity_id,assignment_id=assignment)
        return ctx


class EditorialTagContextView(PrivateTagsView):
    def get(self,request,tenant_id):
        domain,managed,enabled=authority_for(tenant_id)
        if not managed:return Response({'mode':'legacy','enabled':False})
        if not enabled:return Response({'mode':'unavailable','enabled':False})
        ctx=self.context(request,tenant_id)
        catalog=tags.read_catalog(**ctx)
        can_create=access.assess_access(**ctx,capability=access.Capability.CREATE_SHARED_TAG).allowed
        from crm.models import ContactDomainAuthority
        contact_journey = settings.CONTACT_WRITER_ENABLED is True and ContactDomainAuthority.objects.filter(sharing_domain_id=domain).exists()
        return Response({'mode':'shared','enabled':True,'shared_catalog':catalog,'can_create_shared':can_create,'profile_journey':settings.CANONICAL_WRITER_ENABLED is True and settings.TENANT_NOTE_OVERLAYS_ENABLED is True,'contact_journey':contact_journey})
    def post(self,request,tenant_id):
        ctx=self.context(request,tenant_id)
        if not isinstance(request.data,dict) or set(request.data)!={'kind','name'} or request.data.get('kind')!='shared_editorial':raise ValidationError({'code':'EXPLICIT_SHARED_KIND_REQUIRED'})
        tag_id=tags.create_shared_tag(name=request.data['name'],**ctx)
        row=SharedEditorialTag.objects.filter(pk=tag_id,sharing_domain_id=ctx['sharing_domain_id']).values('id','name','slug').get()
        return Response(dict(row,kind='shared_editorial'),status=201)


class ProfileEditorialTagsView(PrivateTagsView):
    def get(self,request,tenant_id,entity_type,entity_id):
        ctx=self.context(request,tenant_id,entity_type,entity_id)
        result=tags.read_profile_tags(**ctx)
        result['internal_catalog']=tags.read_internal_catalog(**ctx)
        # UI hints only. Every mutation freshly authorizes inside its own boundary.
        cap=access.Capability.EDIT_PUBLISHED_CORE if entity_type=='organization' and tags.CASES[entity_type][0].objects.filter(pk=entity_id,is_published=True).exists() else access.Capability.EDIT_SHARED_CORE
        result['can_write_shared']=access.assess_access(**ctx,capability=cap).allowed
        result['can_write_internal']=access.assess_access(**ctx,capability=access.Capability.WRITE_PRIVATE_OVERLAY).allowed
        return Response(result)
    def put(self,request,tenant_id,entity_type,entity_id):
        if settings.CANONICAL_WRITER_ENABLED is True and settings.TENANT_NOTE_OVERLAYS_ENABLED is True:
            raise NotFound() # Complete managed saves use the shared atomic profile writer.
        ctx=self.context(request,tenant_id,entity_type,entity_id)
        if not isinstance(request.data,dict) or set(request.data)!={'revision','shared_ids','internal_names','operation_id'}:raise ValidationError({'code':'EXPLICIT_TYPED_TAG_PAYLOAD_REQUIRED'})
        revision=tags.write_profile_tags(expected_revision=request.data['revision'],shared_ids=request.data['shared_ids'],internal_names=request.data['internal_names'],operation_id=request.data['operation_id'],**ctx)
        return Response({'revision':revision,'saved':True})


class ProfileTagReadBackView(PrivateTagsView):
    def post(self,request,tenant_id,entity_type,entity_id):
        ctx=self.context(request,tenant_id,entity_type,entity_id)
        if not isinstance(request.data,dict) or set(request.data)!={'before_revision','operation_id'}:raise ValidationError({'code':'EXPLICIT_REVISION_REQUIRED'})
        return Response(tags.read_profile_write(before_revision=request.data['before_revision'],operation_id=request.data['operation_id'],**ctx))
