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


class OrganizationPlace(models.Model):
    organization=models.ForeignKey('crm.Organization',on_delete=models.PROTECT,related_name='structured_places')
    sharing_domain=models.ForeignKey('crm.SharingDomain',on_delete=models.PROTECT)
    place=models.ForeignKey(Place,on_delete=models.PROTECT,related_name='organization_links')
    role=models.CharField(max_length=24,choices=[('BASE','Base'),('ACTIVITY_LOCATION','Aktivitetssted'),('OTHER','Annet')],default='BASE')
    is_primary=models.BooleanField(default=False)
    is_public=models.BooleanField(default=False)
    active=models.BooleanField(default=True)
    raw_text=models.TextField(blank=True)
    provenance=models.JSONField(default=dict)
    revision=models.PositiveBigIntegerField(default=1)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['organization'],condition=models.Q(active=True,is_primary=True),name='org_place_one_active_primary'),models.UniqueConstraint(fields=['organization','place','role'],condition=models.Q(active=True),name='org_place_active_unique'),models.CheckConstraint(condition=models.Q(role__in=['BASE','ACTIVITY_LOCATION','OTHER']),name='org_place_role_valid'),models.CheckConstraint(condition=models.Q(revision__gt=0),name='org_place_revision_positive'),models.CheckConstraint(condition=models.Q(active=True)|models.Q(is_primary=False,is_public=False),name='org_place_inactive_private')]


class PersonPlace(models.Model):
    person=models.ForeignKey('crm.Person',on_delete=models.PROTECT,related_name='structured_places')
    sharing_domain=models.ForeignKey('crm.SharingDomain',on_delete=models.PROTECT)
    place=models.ForeignKey(Place,on_delete=models.PROTECT,related_name='person_links')
    role=models.CharField(max_length=24,choices=[('BASE','Base'),('ACTIVITY_LOCATION','Aktivitetssted'),('OTHER','Annet')],default='BASE')
    is_primary=models.BooleanField(default=False)
    is_public=models.BooleanField(default=False)
    active=models.BooleanField(default=True)
    raw_text=models.TextField(blank=True)
    provenance=models.JSONField(default=dict)
    revision=models.PositiveBigIntegerField(default=1)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['person'],condition=models.Q(active=True,is_primary=True),name='person_place_one_active_primary'),models.UniqueConstraint(fields=['person','place','role'],condition=models.Q(active=True),name='person_place_active_unique'),models.CheckConstraint(condition=models.Q(role__in=['BASE','ACTIVITY_LOCATION','OTHER']),name='person_place_role_valid'),models.CheckConstraint(condition=models.Q(revision__gt=0),name='person_place_revision_positive'),models.CheckConstraint(condition=models.Q(active=True)|models.Q(is_primary=False,is_public=False),name='person_place_inactive_private')]


class PlaceRelationCommit(SharingRecord):
    operation_id=models.UUIDField(unique=True)
    transaction_id=models.PositiveBigIntegerField()
    actor_id=models.PositiveBigIntegerField()
    tenant_id=models.PositiveBigIntegerField()
    sharing_domain_id=models.PositiveBigIntegerField()
    assignment_id=models.PositiveBigIntegerField()
    agreement_id=models.PositiveBigIntegerField()
    entity_type=models.CharField(max_length=16,choices=[('organization','Aktør'),('person','Person')])
    entity_id=models.PositiveBigIntegerField()
    before_token=models.CharField(max_length=64)
    after_token=models.CharField(max_length=64)
    payload=models.JSONField(default=dict)
    organization_ids=models.JSONField(default=list)
    publication_confirmed=models.BooleanField(default=False)
    occurred_at=models.DateTimeField()


class PlaceDomainAuthority(SharingRecord):
    """One-way evidence of a separately approved fresh geographic mapping."""
    sharing_domain=models.OneToOneField('crm.SharingDomain',on_delete=models.PROTECT)
    source_digest=models.CharField(max_length=64)
    approval_reference=models.CharField(max_length=255)
    actor_id=models.PositiveBigIntegerField()
    created_at=models.DateTimeField(auto_now_add=True)


class GeographicTenantRuleSet(models.Model):
    sharing_domain=models.ForeignKey('crm.SharingDomain',on_delete=models.PROTECT)
    version=models.PositiveIntegerField()
    name=models.CharField(max_length=255)
    status=models.CharField(max_length=16,choices=[('ACTIVE','Aktiv'),('RETIRED','Historisk')])
    valid_from=models.DateTimeField()
    valid_to=models.DateTimeField(null=True,blank=True)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['sharing_domain','version'],name='geography_version_unique'),models.UniqueConstraint(fields=['sharing_domain'],condition=models.Q(status='ACTIVE'),name='geography_one_active_ruleset'),models.CheckConstraint(condition=models.Q(version__gt=0),name='geography_version_positive'),models.CheckConstraint(condition=models.Q(status__in=['ACTIVE','RETIRED']),name='geography_status_valid')]


class GeographicTenantRule(SharingRecord):
    ruleset=models.ForeignKey(GeographicTenantRuleSet,on_delete=models.PROTECT,related_name='rules')
    namespace=models.CharField(max_length=64)
    code=models.CharField(max_length=64)
    source_version=models.CharField(max_length=80)
    label=models.CharField(max_length=255)
    tenant=models.ForeignKey('crm.Tenant',on_delete=models.PROTECT)
    class Meta(SharingRecord.Meta):
        constraints=[models.UniqueConstraint(fields=['ruleset','namespace','code','tenant'],name='geography_rule_unique')]


class GeographicRuleChange(SharingRecord):
    operation_id=models.UUIDField(unique=True)
    transaction_id=models.PositiveBigIntegerField()
    ruleset=models.ForeignKey(GeographicTenantRuleSet,on_delete=models.PROTECT)
    actor_id=models.PositiveBigIntegerField()
    tenant_id=models.PositiveBigIntegerField()
    sharing_domain_id=models.PositiveBigIntegerField()
    agreement_id=models.PositiveBigIntegerField()
    before_token=models.CharField(max_length=64)
    after_token=models.CharField(max_length=64)
    payload=models.JSONField(default=dict)
    occurred_at=models.DateTimeField()
