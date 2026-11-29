"""Future synthetic cutover fixture. Never imported by runtime or operators."""
from datetime import timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from crm.models import (Tenant,Organization,Person,OrganizationTenantAssignment,PersonTenantAssignment,OrganizationImageHome,TenantMembership,SharingAgreement,SharingAgreementAcceptance,OrganizationNoteOverlay,PersonNoteOverlay)
from crm.test_phase6a1_foundation import fixture_assignment
from crm.services import image_home,tenant_note_copy
from crm.services.domain_backfill import database_identity


def prepare_synthetic_cutover(domain):
    if getattr(domain,'_synthetic_cutover_prepared',False):return
    tenants=list(Tenant.objects.filter(sharing_domain=domain).order_by('pk'))
    if not tenants:return
    operator,_=get_user_model().objects.get_or_create(username=f'synthetic-cutover-operator-{domain.pk}',defaults={'is_active':True,'is_staff':True,'is_superuser':True})
    for tenant in tenants:
        TenantMembership.objects.get_or_create(user=operator,tenant=tenant,defaults={'role':'redigerer','is_active':True})
    agreement=SharingAgreement.objects.filter(sharing_domain=domain,effective_at__lte=timezone.now()).order_by('-effective_at').first()
    if agreement is None:agreement=SharingAgreement.objects.create(sharing_domain=domain,version=1,text='SYNTHETIC ONLY',effective_at=timezone.now()-timedelta(days=1),created_by=operator)
    SharingAgreementAcceptance.objects.get_or_create(user=operator,agreement=agreement,defaults={'tenant':tenants[0]})
    for model,assignments,key in ((Organization,OrganizationTenantAssignment,'organization'),(Person,PersonTenantAssignment,'person')):
        for entity in model.objects.filter(sharing_domain=domain).order_by('pk'):
            assignment=assignments.objects.filter(**{key:entity,'tenant_id':entity.tenant_id}).first()
            if assignment is None:assignment=fixture_assignment(assignments,**{key:entity,'tenant_id':entity.tenant_id})
            if model is Organization and not OrganizationImageHome.objects.filter(organization=entity).exists():
                with override_settings(STRICT_TENANT_ACCESS_ENABLED=True,SHARING_ACCESS_ENABLED=True,CANONICAL_WRITER_ENABLED=True):
                    image_home.establish_legacy_home(user_id=operator.pk,tenant_id=entity.tenant_id,sharing_domain_id=domain.pk,entity_type='organization',entity_id=entity.pk,assignment_id=assignment.pk,expected_stamp=str(entity.canonical_write_stamp),operation_id=str(uuid4()),approval_reference='SYNTHETIC ONLY',code_baseline='c'*40)
    # An already prepared fixture must never overwrite or replay old values.
    if OrganizationNoteOverlay.objects.filter(assignment__organization__sharing_domain=domain).exists() or PersonNoteOverlay.objects.filter(assignment__person__sharing_domain=domain).exists():
        domain._synthetic_cutover_prepared=True
        return
    mapping={'domain':{'id':domain.pk,'slug':domain.slug,'name':domain.name},'tenants':[{'id':t.pk,'slug':t.slug,'name':t.name} for t in tenants]}
    options={'environment':'synthetic','expected_database':database_identity(),'operator_id':operator.pk,'code_baseline':'c'*40}
    with TemporaryDirectory(prefix='synthetic-note-copy-') as directory,override_settings(STRICT_TENANT_ACCESS_ENABLED=False,TENANT_NOTE_OVERLAYS_ENABLED=True):
        plan=tenant_note_copy.dry_run(mapping,**options)
        if sum(row['candidates'] for row in plan['plan']['summary'])==0:
            domain._synthetic_cutover_prepared=True
            return
        assert plan['state']=='READY',plan['plan']['blockers']
        tenant_note_copy.apply_copy(mapping=mapping,expected_digest=plan['plan']['digest'],batch_id=f'synthetic-{domain.pk}',manifest_path=str(Path(directory)/'copy.json'),**options)

    domain._synthetic_cutover_prepared=True
