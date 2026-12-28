"""No legacy permission fallback. Authenticated actor is bound server-side."""
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, ValidationError
from crm.sharing_tag_views import PrivateTagsView
from crm.services import managed_profiles as profiles, canonical_writer as core, contact_writes

class ManagedProfileView(PrivateTagsView):
    http_method_names=["get","put","head","options"]
    def context(self,request,tenant_id,entity_type=None,entity_id=None):
        ctx=super().context(request,tenant_id,entity_type,entity_id)
        try:profiles.enabled(ctx['sharing_domain_id'])
        except profiles.ManagedProfileError:raise NotFound()
        return ctx
    def handle_exception(self,error):
        if isinstance(error,(profiles.ManagedProfileError,core.CanonicalWriteError,contact_writes.ContactWriteError)):
            code=str(error)
            status=503 if code=='WRITE_OUTCOME_REQUIRES_READBACK' else 409 if code in ('STALE_REVISION','OPERATION_ALREADY_COMMITTED','NO_CHANGES','STALE_AUTHORIZATION_OR_REVISION') else 400 if code.startswith('INVALID_') or code=='GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED' else 403
            return Response({'code':code,'detail':'Endringen kunne ikke bekreftes. Utkastet er beholdt.'},status=status)
        return super().handle_exception(error)
    def get(self,request,tenant_id,entity_type,entity_id):
        return Response(profiles.read_profile(**self.context(request,tenant_id,entity_type,entity_id)))
    def put(self,request,tenant_id,entity_type,entity_id):
        ctx=self.context(request,tenant_id,entity_type,entity_id)
        keys={'revision','operation_id','values','note_patch','tag_patch','confirmed_public'}
        if not isinstance(request.data,dict) or set(request.data)-{'actor_contacts','publication_revision'}!=keys:raise ValidationError({'code':'EXPLICIT_PROFILE_PAYLOAD_REQUIRED'})
        if type(request.data['confirmed_public']) is not bool:raise ValidationError({'code':'EXPLICIT_CONFIRMATION_REQUIRED'})
        from django.conf import settings
        if ("actor_contacts" in request.data or "publication_revision" in request.data
                or (settings.CONTACT_WRITER_ENABLED and entity_type == "organization"
                    and isinstance(request.data["values"], dict) and "is_published" in request.data["values"])):
            from crm.services.actor_contact_form import write
            return Response(write(ctx, request.data))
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


class ManagedActorCreateView(ManagedProfileView):
    http_method_names = ["post", "options"]

    def post(self, request, tenant_id):
        from crm.services import canonical_assignments, managed_actor_creation, place_relations, places
        ctx = self.context(request, tenant_id)
        try:
            result = managed_actor_creation.create(actor=request.user, ctx=ctx, command=request.data)
        except canonical_assignments.AssignmentError as error:
            raise profiles.ManagedProfileError(str(error)) from None
        except (place_relations.RelationError, places.PlaceError):
            raise profiles.ManagedProfileError("INVALID_PLACE") from None
        return Response(result, status=201)


class ManagedActorRegistryView(ManagedProfileView):
    http_method_names = ["post", "options"]

    def post(self, request, tenant_id):
        from crm.services import shared_editorial_tags as tags, sharing_access as access
        from crm.services.editor_brreg import RegistryError, lookup

        if not isinstance(request.data, dict) or set(request.data) != {"organization_id", "query"}:
            raise profiles.ManagedProfileError("INVALID_FIELDS")
        actor_id = request.data["organization_id"]
        if actor_id is not None and (type(actor_id) is not int or actor_id <= 0):
            raise profiles.ManagedProfileError("INVALID_SCOPE")

        def authorize():
            ctx = self.context(request, tenant_id, "organization" if actor_id else None, actor_id)
            with core._boundary():
                if actor_id is None:
                    _, decision = tags.lock_context(ctx, access.Capability.CREATE_SHARED_ORGANIZATION, object_required=False)
                else:
                    entity, _ = tags.lock_context(ctx, access.Capability.READ_PRIVATE_OVERLAY)
                    capability = access.Capability.EDIT_PUBLISHED_CORE if entity.is_published else access.Capability.EDIT_SHARED_CORE
                    decision = access.assess_access(**ctx, capability=capability)
                    if not decision.allowed:
                        raise profiles.ManagedProfileError("ACCESS_DENIED")
                return ctx, decision.agreement_id

        before = authorize()
        try:
            result = Response({"candidates": lookup(request.data["query"])})
        except RegistryError as exc:
            result = Response({"code": exc.code, "detail": str(exc)}, status=exc.status)
        if authorize() != before:
            raise profiles.ManagedProfileError("ACCESS_DENIED")
        return result
