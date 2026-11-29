"""Opt-in local synthetic fixture. Never a staging operator or application path."""
import os,json
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django
django.setup()
from django.db import connection
from crm.models import ContactDomainAuthority
if os.getenv('CONTACT_E2E_FIXTURE_ENABLED')!='synthetic-only' or connection.settings_dict['NAME']!='kn_6b_e2e' or connection.settings_dict['HOST']!='127.0.0.1':
    raise RuntimeError('Requires explicit local isolated kn_6b_e2e database.')
if ContactDomainAuthority.objects.exists():raise RuntimeError('Fixture requires empty isolated database; never resets data.')
from crm.test_contact_writes import ContactWriteTests
fixture=ContactWriteTests('test_atomic_multi_channel_primary_relation_title_and_legacy_preservation')
fixture.setUp()
fixture.user.set_password('synthetic-contact-only')
fixture.user.save(update_fields=['password'])
print(json.dumps({'synthetic_only':True,'tenant_id':fixture.tenant.pk,'person_id':fixture.person.pk,'actor_ids':[a.pk for a in fixture.actors]}))
