"""Inactive, actor-bound canonical assignment and image-home operations."""
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from crm.managed_profile_views import ManagedProfileView
from crm.services import canonical_assignments as assignments,image_home as homes

class AssignmentView(ManagedProfileView):
    def handle_exception(self,error):
        if isinstance(error,(assignments.AssignmentError,homes.ImageHomeError)):
            code=str(error)
            status=409 if code in ('STALE_REVISION','OPERATION_ALREADY_COMMITTED','ALREADY_ASSIGNED','IMAGE_HOME_ALREADY_EXISTS','NO_CHANGES') else 400 if code.startswith('INVALID_') or code.endswith('_REQUIRED') else 403
            return Response({'code':code,'detail':'Endringen kunne ikke bekreftes. Les gjeldende status før ny handling.'},status=status)
        return super().handle_exception(error)
    @staticmethod
    def payload(request,keys):
        if not isinstance(request.data,dict) or set(request.data)!=set(keys):raise ValidationError({'code':'EXPLICIT_OPERATION_PAYLOAD_REQUIRED'})
        return request.data

class CanonicalMatchView(AssignmentView):
    http_method_names=['get','head','options']
    def get(self,request,tenant_id,entity_type):
        return Response(assignments.match_existing(query=request.query_params.get('q',''),entity_type=entity_type,**self.context(request,tenant_id)))

class CanonicalCreateView(AssignmentView):
    http_method_names=['post','options']
    def post(self,request,tenant_id):
        ctx=self.context(request,tenant_id)
        payload=self.payload(request,('values','tenant_ids','home_tenant_id','operation_id'))
        return Response(assignments.create_organization(**payload,**ctx),status=201)

class CanonicalAddView(AssignmentView):
    http_method_names=['post','options']
    def post(self,request,tenant_id,entity_type,entity_id):
        ctx=self.context(request,tenant_id)
        payload=self.payload(request,('expected_stamp','operation_id'))
        return Response(assignments.add_to_own_tenant(entity_type=entity_type,entity_id=entity_id,**payload,**ctx),status=201)

class AssignmentReadBackView(AssignmentView):
    http_method_names=['post','options']
    def post(self,request,tenant_id):
        return Response(assignments.read_operation(**self.payload(request,('operation_id',)),**self.context(request,tenant_id)))

class ImageHomeView(AssignmentView):
    http_method_names=['get','put','head','options']
    def get(self,request,tenant_id,entity_id):
        return Response(homes.home_context(**self.context(request,tenant_id,'organization',entity_id)))
    def put(self,request,tenant_id,entity_id):
        ctx=self.context(request,tenant_id,'organization',entity_id)
        return Response(homes.transfer_home(**self.payload(request,('expected_revision','target_assignment_id','operation_id','confirmed')),**ctx))

class ImageHomeReadBackView(AssignmentView):
    http_method_names=['post','options']
    def post(self,request,tenant_id,entity_id):
        return Response(homes.read_home_operation(**self.payload(request,('operation_id',)),**self.context(request,tenant_id,'organization',entity_id)))
