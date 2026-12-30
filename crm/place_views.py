"""Explicit, inactive place actions. Route tenant and authenticated actor are server-bound."""
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import NotFound,ValidationError
from crm.models import Tenant,GlobalPlaceGrant
from crm.services import places,place_sources,sharing_access as access,canonical_writer,shared_editorial_tags


class PlaceView(APIView):
    permission_classes=[IsAuthenticated]
    def finalize_response(self,request,response,*args,**kwargs):
        response=super().finalize_response(request,response,*args,**kwargs)
        response['Cache-Control']='private, no-store, max-age=0';response['Pragma']='no-cache'
        return response
    def context(self,request,tenant_id):
        if not all(getattr(settings,n) is True for n in ('PLACE_READ_ENABLED','STRICT_TENANT_ACCESS_ENABLED','SHARING_ACCESS_ENABLED')):raise NotFound()
        tenant=Tenant.objects.only('sharing_domain_id').filter(pk=tenant_id).first()
        if not tenant or tenant.sharing_domain_id is None:raise NotFound()
        return dict(user_id=request.user.pk,tenant_id=tenant_id,sharing_domain_id=tenant.sharing_domain_id)
    def handle_exception(self,error):
        if isinstance(error,(places.PlaceError,place_sources.SourceError,canonical_writer.CanonicalWriteError,shared_editorial_tags.SharedTagError)):
            code=str(error)
            status=403 if code in ('INVALID_MEMBERSHIP','AGREEMENT_REQUIRED','CAPABILITY_DENIED','ACCESS_DENIED','INVALID_SCOPE','INVALID_ASSIGNMENT') else 503 if code in ('WRITE_OUTCOME_REQUIRES_READBACK','PLACE_READ_FAILED','PROVIDER_UNAVAILABLE') else 409 if code in ('STALE_REVISION','OPERATION_ALREADY_COMMITTED','SIMILAR_PLACES_REQUIRE_SELECTION','PLACE_SOURCE_CONFLICT','PLACE_REDIRECT_CONFLICT','PLACE_HISTORY_CONFLICT','PLACE_INACTIVE') else 400 if code.startswith(('INVALID_','EXPLICIT_','MANUAL_','HISTORICAL_','SOURCE_','STALE_SOURCE_','GLOBAL_CONFIRMATION')) else 403
            return Response({'code':code,'detail':'Stedshandlingen kunne ikke bekreftes. Behold utkastet og kontroller valget.'},status=status)
        if isinstance(error,places.Place.DoesNotExist):return super().handle_exception(NotFound())
        return super().handle_exception(error)


class PlaceCatalogView(PlaceView):
    def get(self,request,tenant_id):
        ctx=self.context(request,tenant_id)
        if set(request.query_params)-{'q','country_code','kind'}:raise ValidationError({'code':'INVALID_PLACE_QUERY'})
        return Response(places.search(query=request.query_params.get('q',''),country_code=request.query_params.get('country_code') or None,kind=request.query_params.get('kind') or None,**ctx))
    def post(self,request,tenant_id):
        ctx=self.context(request,tenant_id);data=request.data
        if not isinstance(data,dict) or set(data)-{'import_review'} not in ({'operation_id','manual'},{'operation_id','source_key'},{'operation_id','confirmation_token'}):raise ValidationError({'code':'EXPLICIT_PLACE_BASIS_REQUIRED'})
        if 'import_review' in data and not isinstance(data['import_review'],dict):
            raise ValidationError({'code':'INVALID_IMPORT_REVIEW'})
        return Response(places.create(**data,**ctx),status=201)


class PlaceContextView(PlaceView):
    def get(self,request,tenant_id):
        if settings.PLACE_READ_ENABLED is not True:return Response({'enabled':False,'can_create':False,'can_manage':False})
        ctx=self.context(request,tenant_id)
        with places.boundary():
            places.authorize(ctx,access.Capability.READ_PLACES)
            can_create=settings.PLACE_WRITE_ENABLED is True and settings.CANONICAL_WRITER_ENABLED is True and access.assess_access(**ctx,capability=access.Capability.CREATE_PLACE).allowed
            from django.db.models import Q
            from django.utils import timezone
            can_manage=can_create and GlobalPlaceGrant.objects.filter(user_id=request.user.pk,revocation__isnull=True).filter(Q(expires_at__isnull=True)|Q(expires_at__gt=timezone.now())).exists()
            return Response({'enabled':True,'can_create':can_create,'can_manage':can_manage,'provider_lookup':settings.PLACE_PROVIDER_LOOKUP_ENABLED is True,'geographic_suggestions':settings.GEOGRAPHIC_SUGGESTIONS_ENABLED is True})


class PlaceReadBackView(PlaceView):
    def post(self,request,tenant_id):
        if not isinstance(request.data,dict) or set(request.data)!={'operation_id'}:raise ValidationError({'code':'EXPLICIT_OPERATION_REQUIRED'})
        return Response(places.read_back(**request.data,**self.context(request,tenant_id)))


class PlaceProviderLookupView(PlaceView):
    def post(self,request,tenant_id):
        ctx=self.context(request,tenant_id)
        if not isinstance(request.data,dict) or set(request.data) not in ({'query'},{'query','municipality_code'}):raise ValidationError({'code':'PLACE_QUERY_ONLY'})
        with places.boundary():places.authorize(ctx,access.Capability.READ_PLACES)
        return Response({'sources':place_sources.lookup_ssr(**request.data),'attribution':'© Kartverket — https://www.kartverket.no'})


class PlaceCorrectionView(PlaceView):
    def post(self,request,tenant_id,place_id):
        if not isinstance(request.data,dict) or set(request.data)!={'expected_revision','operation_id','name'}:raise ValidationError({'code':'EXPLICIT_CORRECTION_REQUIRED'})
        return Response(places.propose_correction(place_id=place_id,**request.data,**self.context(request,tenant_id)))


class PlaceGovernView(PlaceView):
    def post(self,request,tenant_id,place_id):
        allowed={'expected_revision','operation_id','action','confirmed_global','name','target_id','target_revision','source_key','confirmation_token'}
        if not isinstance(request.data,dict) or not {'expected_revision','operation_id','action','confirmed_global'}<=set(request.data) or set(request.data)-allowed:raise ValidationError({'code':'EXPLICIT_GOVERNANCE_REQUIRED'})
        return Response(places.govern(place_id=place_id,**request.data,**self.context(request,tenant_id)))
