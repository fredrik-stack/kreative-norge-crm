from rest_framework.response import Response
from rest_framework.exceptions import ValidationError,NotFound
from django.conf import settings
from crm.place_views import PlaceView
from crm.services import geography

class GeographicView(PlaceView):
    def context(self,request,tenant_id):
        if settings.GEOGRAPHIC_SUGGESTIONS_ENABLED is not True:raise NotFound()
        return super().context(request,tenant_id)
    def handle_exception(self,error):
        if isinstance(error,geography.GeographicError):
            code=str(error)
            return Response({'code':code,'detail':'Geografien ble ikke bekreftet. Forslag endrer aldri tilgang eller tilordning.'},status=409 if code in ('STALE_REVISION','OPERATION_ALREADY_COMMITTED')else 400)
        return super().handle_exception(error)

class GeographicRulesView(GeographicView):
    def get(self,request,tenant_id):return Response(geography.read_rules(**self.context(request,tenant_id)))
    def put(self,request,tenant_id):
        if not isinstance(request.data,dict)or set(request.data)not in ({'operation_id','expected_revision','use_default'},{'operation_id','expected_revision','rules'}):raise ValidationError({'code':'EXPLICIT_RULESET_REQUIRED'})
        return Response(geography.install(**request.data,**self.context(request,tenant_id)))

class GeographicReadBackView(GeographicView):
    def post(self,request,tenant_id):
        if not isinstance(request.data,dict)or set(request.data)!={'operation_id'}:raise ValidationError({'code':'EXPLICIT_OPERATION_REQUIRED'})
        return Response(geography.read_back(**request.data,**self.context(request,tenant_id)))

class GeographicSuggestionsView(GeographicView):
    def post(self,request,tenant_id):
        if not isinstance(request.data,dict)or set(request.data)not in ({'place_ids'},{'place_ids','chosen_tenant_id'}):raise ValidationError({'code':'PLACE_IDS_ONLY'})
        return Response(geography.suggest(**request.data,**self.context(request,tenant_id)))
