"""Opt-in local PG16 fixture, never staging. Empty synthetic DB required."""
import os,json
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django;django.setup()
from django.db import connection
from crm.models import Organization,Person,ImportJob,TenantMembership
if os.getenv('IMPORT_V2_E2E_FIXTURE')!='synthetic-only' or connection.settings_dict['NAME'] not in {'kn_7_e2e','kn_7_e2e_r2','kn_7_e2e_r3','kn_7b_integrated'} or connection.settings_dict['HOST']!='127.0.0.1':raise RuntimeError('Requires isolated local kn_7_e2e.')
if Organization.objects.exists() or Person.objects.exists() or ImportJob.objects.exists():raise RuntimeError('Empty isolated database required; no resets.')
from crm import test_places as fixtures
f=fixtures.PlaceTests();f.setUp();f.user.is_superuser=False;f.user.is_staff=False;f.user.set_password('synthetic-import-only');f.user.save()
print(json.dumps({'synthetic_only':True,'username':f.user.username,'tenant_id':f.tenant.pk,'user_id':f.user.pk}))
