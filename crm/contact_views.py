"""Inactive contact aggregate routes. Actor/tenant/domain are server-bound."""
from rest_framework.response import Response
from rest_framework.exceptions import NotFound, ValidationError
from crm.sharing_tag_views import PrivateTagsView
from crm.services import contact_writes as contacts, canonical_writer as core, managed_profiles


class ContactProfileView(PrivateTagsView):
    http_method_names = ['get', 'put', 'head', 'options']

    def context(self, request, tenant_id, person_id):
        ctx = super().context(request, tenant_id, 'person', person_id)
        try: contacts.enabled(ctx['sharing_domain_id'])
        except contacts.ContactWriteError: raise NotFound()
        return ctx

    def handle_exception(self, error):
        if isinstance(error, (contacts.ContactWriteError, core.CanonicalWriteError, managed_profiles.ManagedProfileError)):
            code = str(error)
            status = 503 if code in ('WRITE_OUTCOME_REQUIRES_READBACK','PLACE_PUBLIC_UNAVAILABLE') else 409 if code in ('STALE_REVISION', 'OPERATION_ALREADY_COMMITTED', 'NO_CHANGES', 'CONTACT_IN_USE') else 400 if code.startswith('INVALID_') or code.startswith('EXPLICIT_') or code in ('DUPLICATE_CONTACT','MULTIPLE_PRIMARY_CONTACTS','KEEP_MUST_PRESERVE_CONTACT','GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED') else 403
            return Response({'code': code, 'detail': 'Endringen kunne ikke bekreftes. Utkastet er beholdt; les gjeldende status før ny handling.'}, status=status)
        return super().handle_exception(error)

    def get(self, request, tenant_id, person_id):
        return Response(contacts.read_contact_profile(**self.context(request, tenant_id, person_id)))

    def put(self, request, tenant_id, person_id):
        ctx = self.context(request, tenant_id, person_id)
        keys = {'revision','operation_id','full_name','contact_patch','relation_patch','confirmed_public'}
        if not isinstance(request.data, dict) or set(request.data) - {"profile_patch","expected_public"} != keys:
            raise ValidationError({'code': 'EXPLICIT_CONTACT_AGGREGATE_REQUIRED'})
        data = dict(request.data); data['expected_revision'] = data.pop('revision')
        return Response(contacts.write_contact_profile(**data, **ctx))


class ContactReadBackView(ContactProfileView):
    http_method_names = ['post', 'options']

    def post(self, request, tenant_id, person_id):
        ctx = self.context(request, tenant_id, person_id)
        if not isinstance(request.data, dict) or set(request.data) != {'operation_id','before_revision'}:
            raise ValidationError({'code': 'EXPLICIT_CONTACT_RECEIPT_REQUIRED'})
        return Response(contacts.read_back(**request.data, **ctx))


class ContactPreviewView(ContactProfileView):
    http_method_names = ['post', 'options']

    def post(self, request, tenant_id, person_id):
        ctx = self.context(request, tenant_id, person_id)
        if not isinstance(request.data,dict) or set(request.data)!={'full_name','contact_patch','relation'}:
            raise ValidationError({'code':'EXPLICIT_CONTACT_PREVIEW_REQUIRED'})
        return Response(contacts.preview_contact(**request.data, **ctx))


class ContactCreateView(ContactProfileView):
    http_method_names = ['post','options']

    def creation_context(self,request,tenant_id):
        ctx=PrivateTagsView.context(self,request,tenant_id)
        try:contacts.enabled(ctx['sharing_domain_id'])
        except contacts.ContactWriteError:raise NotFound()
        return ctx

    def post(self,request,tenant_id,organization_id):
        ctx=self.creation_context(request,tenant_id)
        if not isinstance(request.data,dict) or set(request.data)-{"profile_patch","expected_public","place"}!={'operation_id','full_name','contact_patch','relation_patch','confirmed_public'}:
            raise ValidationError({'code':'EXPLICIT_CONTACT_CREATION_REQUIRED'})
        return Response(contacts.create_contact_person(organization_id=organization_id,**request.data,**ctx),status=201)


class ContactCreatedReadBackView(ContactCreateView):
    def post(self,request,tenant_id):
        ctx=self.creation_context(request,tenant_id)
        if not isinstance(request.data,dict) or set(request.data)!={'operation_id'}:
            raise ValidationError({'code':'EXPLICIT_OPERATION_ID_REQUIRED'})
        return Response(contacts.read_created_person(**request.data,**ctx))


class ContactNewPreviewView(ContactCreateView):
    def post(self,request,tenant_id,organization_id):
        ctx=self.creation_context(request,tenant_id)
        if not isinstance(request.data,dict) or set(request.data)!={'full_name','contact_patch','relation'}:
            raise ValidationError({'code':'EXPLICIT_CONTACT_PREVIEW_REQUIRED'})
        return Response(contacts.preview_new_contact(organization_id=organization_id,**request.data,**ctx))


class ActorContactsView(ContactCreateView):
    http_method_names=['get','head','options']
    def get(self,request,tenant_id,organization_id):
        return Response(contacts.actor_contacts(organization_id=organization_id,**self.creation_context(request,tenant_id)))
