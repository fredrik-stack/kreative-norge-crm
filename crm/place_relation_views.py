from rest_framework.response import Response
from rest_framework.exceptions import ValidationError,NotFound,PermissionDenied
from crm.place_views import PlaceView
from crm.models import OrganizationTenantAssignment,PersonTenantAssignment
from crm.services import place_relations as relations


class PlaceProfileView(PlaceView):
    def context(self,request,tenant_id,entity_type=None,entity_id=None):
        ctx=super().context(request,tenant_id)
        if entity_type not in relations.CASES:raise NotFound()
        assignments=OrganizationTenantAssignment if entity_type=='organization' else PersonTenantAssignment
        field=entity_type+'_id'
        assignment=assignments.objects.filter(tenant_id=tenant_id,**{field:entity_id}).values_list('pk',flat=True).first()
        if assignment is None:raise PermissionDenied()
        return {**ctx,'entity_type':entity_type,'entity_id':entity_id,'assignment_id':assignment}
    def handle_exception(self,error):
        if isinstance(error,relations.RelationError):
            code=str(error)
            status=409 if code in ('STALE_REVISION','STALE_PLACE_REFERENCE','OPERATION_ALREADY_COMMITTED','NO_CHANGES','PLACE_INACTIVE','PLACE_REDIRECT_CONFLICT') else 400 if code.startswith(('INVALID_','EXPLICIT_','KEEP_','INACTIVE_','MULTIPLE_','DUPLICATE_','PLACE_LINK_','PUBLICATION_')) else 403
            return Response({'code':code,'detail':'Stedskoblingene ble ikke bekreftet. Behold utkastet og kontroller gjeldende status.'},status=status)
        return super().handle_exception(error)
    def get(self,request,tenant_id,entity_type,entity_id):
        return Response(relations.read(**self.context(request,tenant_id,entity_type,entity_id)))
    def put(self,request,tenant_id,entity_type,entity_id):
        if not isinstance(request.data,dict)or set(request.data)!={'revision','operation_id','rows','confirmed_public'}:raise ValidationError({'code':'EXPLICIT_PLACE_AGGREGATE_REQUIRED'})
        return Response(relations.write(**request.data,**self.context(request,tenant_id,entity_type,entity_id)))


class PlaceProfileReadBackView(PlaceProfileView):
    def post(self,request,tenant_id,entity_type,entity_id):
        if not isinstance(request.data,dict)or set(request.data)!={'operation_id','before_revision'}:raise ValidationError({'code':'EXPLICIT_PLACE_RECEIPT_REQUIRED'})
        return Response(relations.read_back(**request.data,**self.context(request,tenant_id,entity_type,entity_id)))
