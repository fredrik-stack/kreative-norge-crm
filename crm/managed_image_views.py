"""Private image actions reuse existing services and projection under fresh home authorization."""
from uuid import uuid4
from django.db import transaction
from rest_framework.response import Response
from rest_framework.exceptions import NotFound,MethodNotAllowed,ValidationError
from crm.managed_profile_views import ManagedProfileView
from crm.services.images import home_access
from crm.services import shared_editorial_tags as locks,canonical_writer as core,sharing_access as access

# No CRUD serializer, import, AI, refresh-preview or caller-selected method.
NATIVE={
 'discover':('post','discover_images'),'legacy-candidates':('get','legacy_image_candidates'),
 'search-context':('get','image_search_context'),'brave-search':('post','brave_image_search'),
 'url-candidate':('post','pasted_url_image_candidate'),'candidate-preview':('post','candidate_image_preview'),
 'process':('post','process_candidate_image'),'upload-process':('post','process_uploaded_candidate_image'),
 'rendition-preview':('post','rendition_image_preview'),'approve':('post','approve_candidate_image'),
 'state':('get','organization_image_state'),'complete':('post','complete_image'),
 'fallback':('post','image_fallback'),
 'active-preview':('get','active_image_preview'),
}

class ManagedOrganizationImageView(ManagedProfileView):
    http_method_names=['get','post','head','options']
    def get(self,request,**kwargs):return self.invoke(request,**kwargs)
    def post(self,request,**kwargs):return self.invoke(request,**kwargs)
    def invoke(self,request,tenant_id,entity_id,action,**extra):
        ctx=self.context(request,tenant_id,'organization',entity_id)
        if action not in NATIVE and action!='takedown':raise NotFound()
        method=NATIVE[action][0] if action in NATIVE else 'post'
        if request.method.lower() not in (method,'head' if method=='get' else method):raise MethodNotAllowed(request.method)
        if action in home_access.ACTIONS and 'X-Image-Operation-ID' not in request.headers:raise ValidationError({'code':'EXPLICIT_OPERATION_REQUIRED'})
        operation=locks.operation_uuid(request.headers['X-Image-Operation-ID']) if 'X-Image-Operation-ID' in request.headers else uuid4()
        from crm.models import ManagedImageWriteAudit
        from crm.views import OrganizationViewSet
        from crm.services.images.selections import ImageSelectionError
        with home_access.boundary(action=action,actor=request.user,tenant_id=tenant_id,organization_id=entity_id,operation_id=operation) as scope:
            if ManagedImageWriteAudit.objects.filter(operation_id=operation).exists():return Response({'code':'OPERATION_ALREADY_COMMITTED'},status=409)
            native=OrganizationViewSet();native.request=request;native.kwargs={'tenant_id':scope.target_tenant_id,'pk':entity_id}
            native.get_object=lambda:scope.entity
            if action=='takedown':
                keys={'expected_revision','confirmed','reason_code'}
                if not isinstance(request.data,dict) or set(request.data)!=keys or request.data['confirmed'] is not True or type(request.data['expected_revision']) is not int:raise ValidationError({'code':'EXPLICIT_IMAGE_DECISION_REQUIRED'})
                if request.data['expected_revision']!=scope.previous_selection_revision:return Response({'code':'revision_conflict'},status=409)
                try:
                    from crm.services.images.takedown import formal_takedown_organization_image
                    result=formal_takedown_organization_image(actor=request.user,tenant_id=scope.target_tenant_id,organization_id=entity_id,reason_code=request.data['reason_code'])
                    response=Response({'revision':result.selection_revision,'review_event_id':result.review_event_id,'idempotent_retry':result.idempotent_retry,'anchor_cursor':result.anchor_cursor})
                except ImageSelectionError as error:response=native._image_error_response(error)
                except Exception as error:
                    from crm.services.images.takedown import ImageTakedownError
                    if not isinstance(error,ImageTakedownError):raise
                    response=native._image_error_response(error)
            else:response=getattr(native,NATIVE[action][1])(request,tenant_id=scope.target_tenant_id,pk=entity_id,**extra)
            if response.status_code>=400:transaction.set_rollback(True)
            elif action in home_access.ACTIONS:
                home_access.record_success(scope,operation_id=operation)
                if isinstance(response.data,dict):response.data['operation_id']=str(operation)
            return response

class ManagedImageReadBackView(ManagedProfileView):
    http_method_names=['post','options']
    def post(self,request,tenant_id,entity_id):
        ctx=self.context(request,tenant_id,'organization',entity_id)
        if not isinstance(request.data,dict) or set(request.data)!={'operation_id'}:raise ValidationError({'code':'EXPLICIT_OPERATION_REQUIRED'})
        operation=locks.operation_uuid(request.data['operation_id'])
        from crm.models import ManagedImageWriteAudit,OrganizationImageSelection,OrganizationImageHome
        with core._boundary():
            locks.lock_context(ctx,access.Capability.TRANSFER_IMAGE_HOME)
            row=ManagedImageWriteAudit.objects.filter(operation_id=operation,actor_id=request.user.pk,tenant_id=tenant_id,assignment_id=ctx['assignment_id'],sharing_domain_id=ctx['sharing_domain_id'],organization_id=entity_id).first()
            # Former home may read its own receipt, never new private image state.
            own=bool(row and OrganizationImageHome.objects.filter(organization_id=entity_id,assignment_id=ctx['assignment_id'],revision=row.home_revision).exists())
            return Response({'committed':row is not None,'current':bool(own and OrganizationImageSelection.objects.filter(pk=row.selection_id,organization_id=entity_id,tenant_id=tenant_id,revision=row.selection_revision,status='active').exists()),'result':{'selection_id':row.selection_id,'revision':row.selection_revision,'release_id':str(row.release_id) if row.release_id else None,'status':'active'} if row else None})


class ManagedActorImageDraftView(ManagedProfileView):
    """No existing entity, assignment, legacy profile data or image write grant."""
    http_method_names = ["post", "options"]

    def post(self, request, tenant_id, action):
        from crm.views import OrganizationViewSet

        ctx = self.context(request, tenant_id)
        def authorize():
            with core._boundary():
                _, decision = locks.lock_context(ctx, access.Capability.CREATE_SHARED_ORGANIZATION, object_required=False)
                return decision.agreement_id

        agreement = authorize()
        # Transport, image decoding and tmpfs writes must not hold domain locks.
        response = OrganizationViewSet().image_draft(
            request, tenant_id, action, domain_id=ctx["sharing_domain_id"],
        )
        if authorize() != agreement:
            raise core.CanonicalWriteError("ACCESS_DENIED")
        return response
