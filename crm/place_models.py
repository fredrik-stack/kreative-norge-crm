"""Provider-neutral geographic reference data. No coordinates or CRM ownership."""
from django.conf import settings
from django.db import models
from .sharing_records import SharingRecord


class Place(models.Model):
    class Kind(models.TextChoices):
        COUNTRY='COUNTRY','Land'
        REGION='REGION','Region/fylke'
        MUNICIPALITY='MUNICIPALITY','Kommune'
        CITY='CITY','By'
        LOCALITY='LOCALITY','Tettsted/sted'
        TERRITORY='TERRITORY','Territorium'
        OTHER='OTHER','Annet sted'
    class Status(models.TextChoices):
        ACTIVE='ACTIVE','Aktivt'
        INACTIVE='INACTIVE','Deaktivert'
        REDIRECTED='REDIRECTED','Viderekoblet'
    name=models.CharField(max_length=255)
    normalized_name=models.CharField(max_length=255,db_index=True)
    country_code=models.CharField(max_length=2)
    kind=models.CharField(max_length=16,choices=Kind.choices)
    region=models.CharField(max_length=255,blank=True)
    municipality=models.CharField(max_length=255,blank=True)
    locality=models.CharField(max_length=255,blank=True)
    identity_key=models.CharField(max_length=64,unique=True)
    verification=models.CharField(max_length=16,choices=[('SOURCE','Kildebekreftet'),('USER','Brukerbekreftet')])
    status=models.CharField(max_length=16,choices=Status.choices,default=Status.ACTIVE)
    redirect_to=models.ForeignKey('self',null=True,blank=True,on_delete=models.PROTECT,related_name='redirected_places')
    aliases=models.JSONField(default=list)
    administrative_codes=models.JSONField(default=list)
    revision=models.PositiveBigIntegerField(default=1)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.CheckConstraint(condition=models.Q(revision__gt=0),name='place_revision_positive'),
            models.CheckConstraint(condition=models.Q(kind__in=['COUNTRY','REGION','MUNICIPALITY','CITY','LOCALITY','TERRITORY','OTHER']),name='place_kind_valid'),
            models.CheckConstraint(condition=models.Q(verification__in=['SOURCE','USER']),name='place_verification_valid'),
            models.CheckConstraint(condition=(models.Q(status='REDIRECTED',redirect_to__isnull=False)|models.Q(status__in=['ACTIVE','INACTIVE'],redirect_to__isnull=True)),name='place_redirect_state')]


class PlaceSourceIdentity(SharingRecord):
    place=models.ForeignKey(Place,on_delete=models.PROTECT,related_name='sources')
    namespace=models.CharField(max_length=64)
    external_id=models.CharField(max_length=64)
    version=models.CharField(max_length=80)
    valid_from=models.DateField(null=True,blank=True)
    valid_to=models.DateField(null=True,blank=True)
    source_url=models.URLField(max_length=1500)
    attribution=models.CharField(max_length=255)
    checked_at=models.DateTimeField()
    record_digest=models.CharField(max_length=64)
    class Meta(SharingRecord.Meta):
        constraints=[models.UniqueConstraint(fields=['namespace','external_id','version'],name='place_source_identity_unique'),
            models.CheckConstraint(condition=models.Q(valid_to__isnull=True)|models.Q(valid_to__gt=models.F('valid_from')),name='place_source_validity')]


class GlobalPlaceGrant(SharingRecord):
    """Explicit platform registry capability; never inferred from Django/tenant roles."""
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='global_place_grants')
    granted_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='+')
    approval_reference=models.CharField(max_length=255)
    expires_at=models.DateTimeField(null=True,blank=True)
    created_at=models.DateTimeField(auto_now_add=True)


class GlobalPlaceGrantRevocation(SharingRecord):
    grant=models.OneToOneField(GlobalPlaceGrant,on_delete=models.PROTECT,related_name='revocation')
    actor=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT)
    reason=models.CharField(max_length=255)
    created_at=models.DateTimeField(auto_now_add=True)


class PlaceChange(SharingRecord):
    """Immutable audit and exact operation receipt; contains only place data."""
    operation_id=models.UUIDField(unique=True)
    transaction_id=models.PositiveBigIntegerField()
    place=models.ForeignKey(Place,on_delete=models.PROTECT,related_name='changes')
    actor_id=models.PositiveBigIntegerField()
    tenant_id=models.PositiveBigIntegerField()
    sharing_domain_id=models.PositiveBigIntegerField()
    agreement_id=models.PositiveBigIntegerField()
    grant=models.ForeignKey(GlobalPlaceGrant,null=True,on_delete=models.PROTECT)
    action=models.CharField(max_length=32)
    before_token=models.CharField(max_length=64,blank=True)
    after_token=models.CharField(max_length=64)
    payload=models.JSONField(default=dict)
    occurred_at=models.DateTimeField()
