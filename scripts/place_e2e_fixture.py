"""Opt-in isolated PG16 fixture; never resets data or provisions staging access."""
import os,json,uuid
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django;django.setup()
from django.db import connection
from crm.models import Organization,Place,Tenant,TenantMembership
if os.getenv('PLACE_E2E_FIXTURE_ENABLED')!='synthetic-only'or connection.settings_dict['NAME']!='kn_6c_e2e'or connection.settings_dict['HOST']!='127.0.0.1':raise RuntimeError('Requires explicit local isolated kn_6c_e2e database.')
if Organization.objects.exists()or Place.objects.exists():raise RuntimeError('Fixture requires an empty isolated database; never resets data.')
from crm.test_contact_writes import ContactWriteTests
from crm.test_phase6a1_foundation import fixture_bound
from crm.services import geography
fixture=ContactWriteTests('test_atomic_multi_channel_primary_relation_title_and_legacy_preservation');fixture.setUp()
fixture.user.set_password('synthetic-place-only');fixture.user.save(update_fields=['password'])
TenantMembership.objects.filter(user=fixture.user,tenant=fixture.tenant).update(role='gruppeadmin')
for slug in sorted({r[2]for r in geography.DEFAULT_RULES}):fixture_bound(Tenant,name=slug,slug=slug,sharing_domain=fixture.domain)
ctx={k:fixture.ctx[k]for k in ('user_id','tenant_id','sharing_domain_id')}
state=geography.read_rules(**ctx);geography.install(operation_id=str(uuid.uuid4()),expected_revision=state['revision'],use_default=True,**ctx)
print(json.dumps({'synthetic_only':True,'tenant_id':fixture.tenant.pk,'person_id':fixture.person.pk,'actor_ids':[a.pk for a in fixture.actors]}))
