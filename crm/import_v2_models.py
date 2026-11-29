"""Private ADR-013 history, additive to the unconverted legacy ImportJob."""
import uuid
from django.conf import settings
from django.db import models


class ImportFileSnapshot(models.Model):
    class Kind(models.TextChoices):
        ORIGINAL = 'ORIGINAL'
        REPORT = 'REPORT'
    class Availability(models.TextChoices):
        READY = 'READY'
        MISSING = 'MISSING'
        CORRUPT = 'CORRUPT'
        DELETED = 'DELETED'
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey('ImportJob', on_delete=models.PROTECT, related_name='file_snapshots')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    manifest_version = models.PositiveSmallIntegerField(default=1)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    version = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=160, unique=True)
    sha256 = models.CharField(max_length=64)
    size = models.PositiveBigIntegerField()
    source = models.JSONField(default=dict)
    availability = models.CharField(max_length=12, choices=Availability.choices, default=Availability.READY)
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True)
    deletion_receipt = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['job','kind','version'], name='import_file_version_unique'),
            models.CheckConstraint(condition=models.Q(manifest_version=1, version__gte=1), name='import_file_manifest_v1'),
            models.CheckConstraint(condition=models.Q(kind__in=['ORIGINAL','REPORT']), name='import_file_kind'),
            models.CheckConstraint(condition=models.Q(availability__in=['READY','MISSING','CORRUPT','DELETED']), name='import_file_availability'),
            models.CheckConstraint(condition=(models.Q(availability='DELETED',deleted_at__isnull=False)&~models.Q(deletion_receipt={}))|( ~models.Q(availability='DELETED')&models.Q(deleted_at__isnull=True,deletion_receipt={})), name='import_file_deletion_receipt'),
        ]


class ImportDraftState(models.Model):
    job = models.OneToOneField('ImportJob', primary_key=True, on_delete=models.PROTECT, related_name='v2_draft')
    sharing_domain = models.ForeignKey('SharingDomain', on_delete=models.PROTECT)
    source = models.ForeignKey(ImportFileSnapshot, on_delete=models.PROTECT)
    create_operation = models.UUIDField(unique=True)
    create_digest = models.CharField(max_length=64)
    revision = models.PositiveIntegerField(default=0)


class ImportDraftRevision(models.Model):
    job = models.ForeignKey('ImportJob', on_delete=models.PROTECT, related_name='draft_revisions')
    source = models.ForeignKey(ImportFileSnapshot, on_delete=models.PROTECT)
    revision = models.PositiveIntegerField()
    operation_id = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    agreement = models.ForeignKey('SharingAgreement', on_delete=models.PROTECT)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['job','revision'],name='import_draft_revision_unique'),
            models.UniqueConstraint(fields=['job','operation_id'],name='import_draft_operation_unique'),
            models.CheckConstraint(condition=models.Q(revision__gte=1),name='import_draft_positive_revision'),
        ]
