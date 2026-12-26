from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from crm import test_import_v2_start as start
from crm.models import ImportJob, SharingDomainAuthority
from crm.test_cutover_helpers import prepare_synthetic_cutover


@override_settings(**start.FLAGS)
class HistoryTests(TransactionTestCase):
    def setUp(self):
        start.ImportStartTests.setUp(self)
        self.job = ImportJob.objects.create(tenant=self.tenant,created_by=self.user,
            status='AWAITING_REVIEW', filename='historical.csv',file='missing', source_type='CSV',import_mode='COMBINED')
        self.job.rows.create(row_number=1, warnings_json=['=synthetic'])
        prepare_synthetic_cutover(self.domain)
        SharingDomainAuthority.objects.create(sharing_domain=self.domain,actor_id=type(self.user).objects.get(is_superuser=True).pk,
                                              approval_reference='SYNTHETIC ONLY',code_baseline='d'*40)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.root = f'/api/tenants/{self.tenant.pk}/'
        self.history = self.root+'import-v2/history/'
        self.url = f'{self.history}{self.job.pk}/'

    def test_history_does_not_mutate_or_reopen(self):
        before = ImportJob.objects.values().get(pk=self.job.pk)
        response = self.client.get(self.history)
        self.assertEqual(response.status_code, 200)
        self.assertIn('no-store', response['Cache-Control'])
        self.assertFalse(response.json()[0]['source_available'])
        self.assertEqual(response.json()[0]['status'], 'AWAITING_REVIEW')
        self.assertEqual(self.client.get(self.url).json()['rows'][0]['row_number'], 1)
        self.assertIn(b"'=synthetic", self.client.get(self.url+'issues/').content)
        self.assertEqual(self.client.get(self.url+'errors/').status_code, 404)
        self.assertEqual(self.client.post(self.url).status_code,405)
        self.assertEqual(self.client.get(self.root+'import-v2/jobs/').json()['jobs'], [])
        with override_settings(STRICT_TENANT_ACCESS_ENABLED=False,IMPORT_V2_ENABLED=False):
            legacy = self.root+'import-jobs/'
            for suffix in ['',*[f'{self.job.pk}/{action}/' for action in ('upload','preview','commit','decisions','generate-ai')]]:
                self.assertEqual(self.client.post(legacy+suffix).status_code,403)
            self.assertEqual(self.client.get(legacy+f'{self.job.pk}/error-report/').status_code,403)
        self.assertEqual(before, ImportJob.objects.values().get(pk=self.job.pk))

    def test_private_material_needs_job_owner_and_membership(self):
        from django.contrib.auth import get_user_model
        different = get_user_model().objects.exclude(pk=self.user.pk).first()
        self.client.force_authenticate(user=different)
        self.assertEqual(self.client.get(self.history).json(), [])
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.client.force_authenticate(user=self.user)
        self.membership.is_active=False
        self.membership.save()
        for url in [self.history,self.url,self.url+'issues/',self.root+'managed-export-jobs/']:
            self.assertEqual(self.client.get(url).status_code,403)

    @override_settings(IMPORT_V2_ENABLED=False)
    def test_export_queue_survives_import_shutdown(self):
        url = self.root+'managed-export-jobs/'
        response = self.client.post(url, dict(export_type='SEARCH_RESULTS',format='CSV'), format='json')
        self.assertEqual(response.status_code,201)
        self.assertEqual(self.client.get(url).json()[0]['created_by'],self.user.pk)
        self.assertEqual(self.client.get(f"{url}{response.json()['id']}/").json()['status'],'PENDING')
