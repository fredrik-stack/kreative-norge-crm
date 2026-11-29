"""Opt-in isolated synthetic image API for actual Chromium timing, never staging."""
import os,json
os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings')
import django;django.setup()
from django.db import connection
from django.test import override_settings
from django.core.management import call_command
from crm.models import Organization,ImportJob
if os.getenv('IMAGE_CONFIRMATION_BROWSER')!='synthetic-only' or connection.settings_dict['HOST']!='127.0.0.1' or connection.settings_dict['NAME']!='kn_7_image_browser':raise RuntimeError('Requires empty isolated local image browser DB.')
if Organization.objects.exists()or ImportJob.objects.exists():raise RuntimeError('Refusing to reset any data.')
from crm import test_editor_image_publication as fixtures
fixture=fixtures.EditorPublicationTests('test_real_upload_approval_publication_replacement_fallback_and_history')
public_settings=override_settings(**(fixtures.EditorPublicationTests._overridden_settings|{'PUBLIC_MEDIA_ORIGIN':'http://127.0.0.1:4174','PUBLIC_SITE_ORIGIN':'http://127.0.0.1:4174'}));public_settings.enable()
fixture.setUp();fixture.user.set_password('synthetic-image-only');fixture.user.save(update_fields=['password'])
print(json.dumps({'synthetic_only':True,'tenant_id':fixture.tenant.pk,'actor_id':fixture.target.pk,'username':fixture.user.username}),flush=True)
try:call_command('runserver','127.0.0.1:8000',use_reloader=False)
finally:fixture.doCleanups();public_settings.disable()
