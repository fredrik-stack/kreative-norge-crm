from decimal import Decimal
import uuid

from django.db import models
from django.core.exceptions import ValidationError
from django.utils.text import slugify
from django.conf import settings

from .domain_integrity import AssignmentMixin, DomainBindingMixin
from .note_overlays import NoteOverlayMixin
from .sharing_records import SharingRecord

from .validators import (
    validate_e164_phone,
    validate_phone_region,
    validate_sha256,
    validate_storage_key,
)


class AppendOnlyEventError(Exception):
    """Raised when an image review event mutation is attempted through the ORM."""


class ImmutableImageReleaseError(Exception):
    """Raised when an immutable public image release mutation is attempted."""


class ImmutableImportImageDecisionError(Exception):
    """Raised when a reviewed import-image decision is mutated through the ORM."""


IMAGE_REVIEW_EVENT_NULLABLE_LIVE_REFERENCE_FIELDS = frozenset(
    {
        "organization",
        "organization_id",
        "selection",
        "selection_id",
        "rendition_set",
        "rendition_set_id",
        "asset",
        "asset_id",
        "previous_selection",
        "previous_selection_id",
        "restored_from_selection",
        "restored_from_selection_id",
        "actor_user",
        "actor_user_id",
    }
)


def validate_technical_warnings(value) -> None:
    if not isinstance(value, list):
        raise ValidationError("Technical warnings must be a list.")
    if len(value) > 20:
        raise ValidationError("Technical warnings cannot contain more than 20 values.")
    for warning in value:
        if (
            not isinstance(warning, str)
            or not warning.strip()
            or len(warning) > 255
            or "\n" in warning
            or "\r" in warning
        ):
            raise ValidationError(
                "Each technical warning must be non-empty text of at most 255 characters."
            )


class ImageReviewEventBaseQuerySet(models.QuerySet):
    def update(self, **kwargs):
        if not kwargs or any(
            field_name not in IMAGE_REVIEW_EVENT_NULLABLE_LIVE_REFERENCE_FIELDS
            or value is not None
            for field_name, value in kwargs.items()
        ):
            raise AppendOnlyEventError(
                "Image review events only permit nulling live references."
            )
        return super().update(**kwargs)

    def delete(self):
        raise AppendOnlyEventError("Image review events cannot be deleted.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise AppendOnlyEventError("Image review events cannot be bulk-updated.")

    def _update(self, values):
        raise AppendOnlyEventError("Image review events cannot be privately updated.")

    _update.queryset_only = False

    def update_or_create(self, defaults=None, create_defaults=None, **kwargs):
        raise AppendOnlyEventError(
            "Image review events cannot be updated or created by upsert."
        )

    def bulk_create(
        self,
        objs,
        batch_size=None,
        ignore_conflicts=False,
        update_conflicts=False,
        update_fields=None,
        unique_fields=None,
    ):
        if update_conflicts:
            raise AppendOnlyEventError(
                "Image review events cannot be updated by upsert."
            )
        return super().bulk_create(
            objs,
            batch_size=batch_size,
            ignore_conflicts=ignore_conflicts,
            update_conflicts=update_conflicts,
            update_fields=update_fields,
            unique_fields=unique_fields,
        )


class ImageReviewEventQuerySet(ImageReviewEventBaseQuerySet):
    def update(self, **kwargs):
        raise AppendOnlyEventError("Image review events cannot be updated.")


class ImageReviewEventBaseManager(
    models.Manager.from_queryset(ImageReviewEventBaseQuerySet)
):
    use_in_migrations = True


class ImageReviewEventManager(models.Manager.from_queryset(ImageReviewEventQuerySet)):
    use_in_migrations = True


class ImmutableImageReleaseQuerySet(models.QuerySet):
    def create(self, **kwargs):
        raise ImmutableImageReleaseError(
            "Public image releases must be created through the aggregate service."
        )

    def get_or_create(self, defaults=None, **kwargs):
        raise ImmutableImageReleaseError(
            "Public image releases cannot be created through get_or_create."
        )

    def update(self, **kwargs):
        raise ImmutableImageReleaseError("Public image releases cannot be updated.")

    def delete(self):
        raise ImmutableImageReleaseError("Public image releases cannot be deleted.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ImmutableImageReleaseError(
            "Public image releases cannot be bulk-updated."
        )

    def _update(self, values):
        raise ImmutableImageReleaseError(
            "Public image releases cannot be privately updated."
        )

    _update.queryset_only = False

    def update_or_create(self, defaults=None, create_defaults=None, **kwargs):
        raise ImmutableImageReleaseError(
            "Public image releases cannot be updated or created by upsert."
        )

    def bulk_create(
        self,
        objs,
        batch_size=None,
        ignore_conflicts=False,
        update_conflicts=False,
        update_fields=None,
        unique_fields=None,
    ):
        raise ImmutableImageReleaseError(
            "Public image releases must be created through the aggregate service."
        )


class ImmutableImageReleaseManager(
    models.Manager.from_queryset(ImmutableImageReleaseQuerySet)
):
    use_in_migrations = True

    def _insert_from_release_service(self, objs):
        """Private insert primitive for the atomic release aggregate service."""
        objs = list(objs)
        for obj in objs:
            obj.full_clean()
        return models.QuerySet.bulk_create(self.get_queryset(), objs)


class ImmutableImportImageDecisionQuerySet(models.QuerySet):
    def create(self, **kwargs):
        raise ImmutableImportImageDecisionError(
            "Import image decisions must be created through the typed domain service."
        )

    def get_or_create(self, defaults=None, **kwargs):
        raise ImmutableImportImageDecisionError(
            "Import image decisions must be created through the typed domain service."
        )

    def update(self, **kwargs):
        raise ImmutableImportImageDecisionError(
            "Import image decisions cannot be updated after review."
        )

    def delete(self):
        raise ImmutableImportImageDecisionError(
            "Import image decisions cannot be deleted after review."
        )

    def bulk_update(self, objs, fields, batch_size=None):
        raise ImmutableImportImageDecisionError(
            "Import image decisions cannot be bulk-updated after review."
        )

    def _update(self, values):
        raise ImmutableImportImageDecisionError(
            "Import image decisions cannot be privately updated after review."
        )

    _update.queryset_only = False

    def update_or_create(self, defaults=None, create_defaults=None, **kwargs):
        raise ImmutableImportImageDecisionError(
            "Import image decisions cannot be updated by upsert."
        )

    def bulk_create(
        self,
        objs,
        batch_size=None,
        ignore_conflicts=False,
        update_conflicts=False,
        update_fields=None,
        unique_fields=None,
    ):
        raise ImmutableImportImageDecisionError(
            "Import image decisions must be created through the typed domain service."
        )


class ImmutableImportImageDecisionManager(
    models.Manager.from_queryset(ImmutableImportImageDecisionQuerySet)
):
    use_in_migrations = True

    def _insert_from_import_service(self, objs):
        """Private insert primitive for the typed import-image decision service."""
        objs = list(objs)
        for obj in objs:
            obj.full_clean()
        return models.QuerySet.bulk_create(self.get_queryset(), objs)


def import_job_upload_to(instance, filename: str) -> str:
    return f"imports/tenant_{instance.tenant_id}/job_{instance.id or 'new'}/{filename}"


def import_job_report_upload_to(instance, filename: str) -> str:
    return f"imports/tenant_{instance.tenant_id}/job_{instance.id or 'new'}/reports/{filename}"


def export_job_upload_to(instance, filename: str) -> str:
    return f"exports/tenant_{instance.tenant_id}/job_{instance.id or 'new'}/{filename}"


class SharingDomain(models.Model):
    """Explicit future sharing boundary; no implicit tenant binding."""

    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.name


class Tenant(DomainBindingMixin):
    sharing_domain = models.ForeignKey(
        SharingDomain, null=True, blank=True, on_delete=models.PROTECT,
        related_name="tenants",
    )
    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    default_phone_region = models.CharField(
        max_length=2,
        null=True,
        blank=True,
        validators=[validate_phone_region],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        base_manager_name = "objects"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(default_phone_region__isnull=True)
                    | models.Q(default_phone_region__regex=r"^[A-Z]{2}$")
                ),
                name="tenant_phone_region_format",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class TenantMembership(models.Model):
    class Role(models.TextChoices):
        SUPERADMIN = "superadmin", "Superadmin"
        GRUPPEADMIN = "gruppeadmin", "Gruppeadmin"
        REDIGERER = "redigerer", "Redigerer"
        LESER = "leser", "Leser"

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tenant_memberships")
    role = models.CharField(max_length=24, choices=Role.choices)
    # ADR-011 and opt-in strict tenant access use this; legacy mode ignores it.
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("tenant", "user")]
        indexes = [
            models.Index(fields=["tenant", "role"]),
            models.Index(fields=["user", "role"]),
        ]
        ordering = ["tenant__name", "user__username"]

    def __str__(self) -> str:
        return f"{self.user} @ {self.tenant} ({self.get_role_display()})"


class ImageAsset(models.Model):
    class OriginalFormat(models.TextChoices):
        JPEG = "jpeg", "JPEG"
        PNG = "png", "PNG"
        WEBP = "webp", "WebP"

    FORMAT_MIME_TYPES = {
        OriginalFormat.JPEG: "image/jpeg",
        OriginalFormat.PNG: "image/png",
        OriginalFormat.WEBP: "image/webp",
    }

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="image_assets")
    private_storage_key = models.CharField(max_length=1024, validators=[validate_storage_key])
    checksum_sha256 = models.CharField(max_length=64, validators=[validate_sha256])
    original_format = models.CharField(max_length=8, choices=OriginalFormat.choices)
    mime_type = models.CharField(max_length=100)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    file_size_bytes = models.PositiveBigIntegerField()
    validation_version = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "private_storage_key"],
                name="image_asset_tenant_private_key_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(width__gt=0),
                name="image_asset_width_gt_0",
            ),
            models.CheckConstraint(
                condition=models.Q(height__gt=0),
                name="image_asset_height_gt_0",
            ),
            models.CheckConstraint(
                condition=models.Q(file_size_bytes__gt=0),
                name="image_asset_size_gt_0",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        expected_mime_type = self.FORMAT_MIME_TYPES.get(self.original_format)
        if expected_mime_type and self.mime_type != expected_mime_type:
            raise ValidationError(
                {"mime_type": f"MIME type must be {expected_mime_type} for {self.original_format}."}
            )

    def __str__(self) -> str:
        return f"ImageAsset #{self.pk or 'new'}"


class ImageRenditionSet(models.Model):
    creation_transaction_id = models.PositiveBigIntegerField(null=True,editable=False)
    creation_operation_id = models.UUIDField(null=True,editable=False)

    class FitMode(models.TextChoices):
        COVER = "cover", "Cover"
        CONTAIN = "contain", "Contain"

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="image_rendition_sets")
    asset = models.ForeignKey(ImageAsset, on_delete=models.PROTECT, related_name="rendition_sets")
    fit_mode = models.CharField(max_length=8, choices=FitMode.choices)
    focus_x = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.5000"))
    focus_y = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("0.5000"))
    zoom = models.DecimalField(max_digits=5, decimal_places=4, default=Decimal("1.0000"))
    processing_version = models.CharField(max_length=64)
    render_config_hash_sha256 = models.CharField(max_length=64, validators=[validate_sha256])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "asset", "render_config_hash_sha256"],
                name="image_rset_tenant_asset_hash_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(focus_x__gte=0, focus_x__lte=1),
                name="image_rset_focus_x_range",
            ),
            models.CheckConstraint(
                condition=models.Q(focus_y__gte=0, focus_y__lte=1),
                name="image_rset_focus_y_range",
            ),
            models.CheckConstraint(
                condition=models.Q(zoom__gte=Decimal("0.1"), zoom__lte=3),
                name="image_rset_zoom_range",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.tenant_id and self.asset_id and self.tenant_id != self.asset.tenant_id:
            raise ValidationError({"asset": "Asset must belong to the same tenant as the rendition set."})

    def __str__(self) -> str:
        return f"ImageRenditionSet #{self.pk or 'new'}"


class ImageRendition(models.Model):
    class Variant(models.TextChoices):
        SQUARE = "square", "Square"
        LANDSCAPE = "landscape", "Landscape"
        SHARE = "share", "Share"

    class OutputFormat(models.TextChoices):
        JPEG = "jpeg", "JPEG"
        PNG = "png", "PNG"
        WEBP = "webp", "WebP"

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="image_renditions")
    rendition_set = models.ForeignKey(
        ImageRenditionSet,
        on_delete=models.PROTECT,
        related_name="renditions",
    )
    variant = models.CharField(max_length=12, choices=Variant.choices)
    output_format = models.CharField(max_length=8, choices=OutputFormat.choices)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    file_size_bytes = models.PositiveBigIntegerField()
    checksum_sha256 = models.CharField(max_length=64, validators=[validate_sha256])
    artifact_storage_key = models.CharField(max_length=1024, validators=[validate_storage_key])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "rendition_set", "variant"],
                name="image_rend_tenant_set_variant_uniq",
            ),
            models.UniqueConstraint(
                fields=["tenant", "artifact_storage_key"],
                name="image_rend_tenant_artifact_key_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(width__gt=0),
                name="image_rend_width_gt_0",
            ),
            models.CheckConstraint(
                condition=models.Q(height__gt=0),
                name="image_rend_height_gt_0",
            ),
            models.CheckConstraint(
                condition=models.Q(file_size_bytes__gt=0),
                name="image_rend_size_gt_0",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if (
            self.tenant_id
            and self.rendition_set_id
            and self.tenant_id != self.rendition_set.tenant_id
        ):
            raise ValidationError(
                {"rendition_set": "Rendition set must belong to the same tenant as the rendition."}
            )

    def __str__(self) -> str:
        return f"ImageRendition #{self.pk or 'new'} ({self.variant})"


class Tag(models.Model):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="tags")
    name = models.CharField(max_length=64)
    slug = models.SlugField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("tenant", "name"), ("tenant", "slug")]
        indexes = [
            models.Index(fields=["tenant", "name"]),
            models.Index(fields=["tenant", "slug"]),
        ]
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "tag"
            slug = base_slug
            suffix = 2
            while Tag.objects.filter(tenant=self.tenant, slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{suffix}"
                suffix += 1
            self.slug = slug
        super().save(*args, **kwargs)


class InternalTag(models.Model):
    """Historical tenant-private editorial data; never part of PUBLIC taxonomy."""
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="internal_tags")
    name = models.CharField(max_length=64)
    slug = models.SlugField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("tenant", "name"), ("tenant", "slug")]
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "internal-tag"
            self.slug = base
            suffix = 2
            while InternalTag.objects.filter(tenant=self.tenant, slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f"{base}-{suffix}"
                suffix += 1
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class SharingDomainAuthority(SharingRecord):
    """One-way cutover boundary, never a membership or capability grant.

    Empty until a separately authorized, verified transition. Runtime flags
    cannot reopen legacy writers after this append-only record exists.
    """
    sharing_domain = models.OneToOneField('SharingDomain', on_delete=models.PROTECT)
    actor_id = models.PositiveBigIntegerField()
    approval_reference = models.CharField(max_length=255)
    code_baseline = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)


class SharedEditorialTag(SharingRecord):
    """Explicit domain vocabulary. Never populated from InternalTag."""
    sharing_domain = models.ForeignKey('SharingDomain', on_delete=models.PROTECT)
    name = models.CharField(max_length=64)
    slug = models.SlugField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta(SharingRecord.Meta):
        abstract = False
        constraints = [
            models.UniqueConstraint(fields=['sharing_domain', 'name'], name='shared_tag_domain_name'),
            models.UniqueConstraint(fields=['sharing_domain', 'slug'], name='shared_tag_domain_slug'),
            models.CheckConstraint(condition=~models.Q(name=''), name='shared_tag_name_present'),
            models.CheckConstraint(condition=~models.Q(slug=''), name='shared_tag_slug_present'),
        ]


class SharedOrganizationTag(models.Model):
    organization = models.ForeignKey('Organization', on_delete=models.PROTECT)
    tag = models.ForeignKey(SharedEditorialTag, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['organization', 'tag'], name='shared_org_tag_unique')]


class SharedPersonTag(models.Model):
    person = models.ForeignKey('Person', on_delete=models.PROTECT)
    tag = models.ForeignKey(SharedEditorialTag, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['person', 'tag'], name='shared_person_tag_unique')]


class EditorialTagMappingBatch(SharingRecord):
    """Atomic commit evidence. No PREPARED row or automatic retry grant."""
    environment = models.CharField(max_length=64)
    database_identity = models.CharField(max_length=255)
    batch_id = models.CharField(max_length=64)
    request_digest = models.CharField(max_length=64)
    plan_digest = models.CharField(max_length=64)
    operator_id = models.PositiveBigIntegerField()
    code_baseline = models.CharField(max_length=40)
    receipt = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta(SharingRecord.Meta):
        abstract = False
        constraints = [models.UniqueConstraint(fields=['environment', 'database_identity', 'batch_id'], name='editorial_batch_identity')]


class LegacyEditorialTagMapping(SharingRecord):
    source = models.OneToOneField(Tag, on_delete=models.PROTECT)
    target = models.ForeignKey(SharedEditorialTag, on_delete=models.PROTECT)
    batch = models.ForeignKey(EditorialTagMappingBatch, on_delete=models.PROTECT)
    source_tenant_id = models.PositiveBigIntegerField()
    source_name = models.CharField(max_length=64)
    source_slug = models.CharField(max_length=80)


class EditorialTagAudit(SharingRecord):
    operation_id = models.UUIDField(null=True, unique=True, editable=False)
    transaction_id = models.PositiveBigIntegerField(default=0, editable=False)
    actor_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField()
    assignment_id = models.PositiveBigIntegerField(null=True)
    agreement_id = models.PositiveBigIntegerField()
    entity_type = models.CharField(max_length=16)
    entity_id = models.PositiveBigIntegerField()
    action = models.CharField(max_length=32)
    before_token = models.CharField(max_length=64, blank=True)
    after_token = models.CharField(max_length=64, blank=True)
    occurred_at = models.DateTimeField()


class Category(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=96, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "category"
            slug = base_slug
            suffix = 2
            while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{suffix}"
                suffix += 1
            self.slug = slug
        super().save(*args, **kwargs)


class Subcategory(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="subcategories")
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=96)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("category", "name"), ("category", "slug")]
        indexes = [
            models.Index(fields=["category", "name"]),
            models.Index(fields=["category", "slug"]),
        ]
        ordering = ["category__name", "name"]

    def __str__(self) -> str:
        return f"{self.category.name}: {self.name}"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "subcategory"
            slug = base_slug
            suffix = 2
            while Subcategory.objects.filter(category=self.category, slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{suffix}"
                suffix += 1
            self.slug = slug
        super().save(*args, **kwargs)


class Organization(DomainBindingMixin):
    sharing_domain = models.ForeignKey(
        SharingDomain, null=True, blank=True, on_delete=models.PROTECT,
        related_name="organizations",
    )
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="organizations")

    canonical_write_stamp = models.UUIDField(default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    org_number = models.CharField(max_length=32, null=True, blank=True)
    email = models.EmailField(null=True, blank=True)
    phone = models.CharField(max_length=64, null=True, blank=True)
    phone_normalized = models.CharField(
        max_length=16,
        null=True,
        blank=True,
        validators=[validate_e164_phone],
    )
    phone_normalization_region = models.CharField(
        max_length=2,
        null=True,
        blank=True,
        validators=[validate_phone_region],
    )

    # MVP: vanlig tekstfelt
    municipalities = models.CharField(
        max_length=255,
        blank=True,
        help_text="Kommune(r), f.eks. Bodø eller Bodø, Tromsø",
    )

    note = models.TextField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)

    is_published = models.BooleanField(default=False)
    publish_phone = models.BooleanField(default=False)

    website_url = models.URLField(null=True, blank=True)
    facebook_url = models.URLField(null=True, blank=True)
    instagram_url = models.URLField(null=True, blank=True)
    tiktok_url = models.URLField(null=True, blank=True)
    linkedin_url = models.URLField(null=True, blank=True)
    youtube_url = models.URLField(null=True, blank=True)

    og_title = models.CharField(max_length=255, null=True, blank=True)
    og_description = models.TextField(null=True, blank=True)
    og_image_url = models.URLField(null=True, blank=True)
    thumbnail_image_url = models.URLField(null=True, blank=True)
    auto_thumbnail_url = models.URLField(null=True, blank=True)
    og_last_fetched_at = models.DateTimeField(null=True, blank=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name="organizations")
    internal_tags = models.ManyToManyField(InternalTag, blank=True, related_name="organizations")
    categories = models.ManyToManyField(Category, blank=True, related_name="organizations")
    subcategories = models.ManyToManyField(Subcategory, blank=True, related_name="organizations")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        base_manager_name = "objects"
        indexes = [
            models.Index(fields=["tenant", "name"]),
            models.Index(fields=["tenant", "org_number"]),
            models.Index(
                fields=["tenant", "phone_normalized"],
                name="org_tenant_phone_norm_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(phone_normalized__isnull=True)
                    | models.Q(phone_normalized__regex=r"^\+[1-9][0-9]{1,14}$")
                ),
                name="org_phone_normalized_e164",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(phone_normalization_region__isnull=True)
                    | models.Q(phone_normalization_region__regex=r"^[A-Z]{2}$")
                ),
                name="org_phone_region_format",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(phone_normalization_region__isnull=True)
                    | models.Q(phone_normalized__isnull=False)
                ),
                name="org_phone_region_requires_norm",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if self.org_number:
            self.org_number = self.org_number.strip().replace(" ", "").replace(".", "")
        super().save(*args, **kwargs)

    def get_primary_link(self) -> str | None:
        for value in [
            self.website_url,
            self.instagram_url,
            self.tiktok_url,
            self.linkedin_url,
            self.facebook_url,
            self.youtube_url,
        ]:
            if value:
                return value
        return None

    def get_primary_link_field(self) -> str | None:
        for field_name in [
            "website_url",
            "instagram_url",
            "tiktok_url",
            "linkedin_url",
            "facebook_url",
            "youtube_url",
        ]:
            if getattr(self, field_name):
                return field_name
        return None

    def get_preview_image_url(self) -> str | None:
        from .services.open_graph import fallback_preview_image

        if self._legacy_image_blocked():
            return None
        return self._legacy_public_image_url() or fallback_preview_image(
            self.get_primary_link()
        )

    def get_public_image_url(self) -> str | None:
        if self._legacy_image_blocked():
            return None
        return self._legacy_public_image_url()

    def _legacy_image_blocked(self) -> bool:
        from .services.images.safety_guards import legacy_image_is_blocked

        cached = getattr(self, "_legacy_image_blocked_result", None)
        if cached is not None:
            return cached
        if not settings.PUBLIC_IMAGE_RELEASE_MATERIALIZATION_ENABLED:
            return False
        if self.pk is None or self.tenant_id is None:
            return True
        blocked = legacy_image_is_blocked(
            tenant_id=self.tenant_id,
            organization_id=self.pk,
        )
        # Django model instances are request-/query-local in these serializers.
        # Reuse one fail-closed decision for thumbnail and preview fields so a
        # slow local bridge cannot multiply the timeout per object.
        self._legacy_image_blocked_result = blocked
        return blocked

    def _legacy_public_image_url(self) -> str | None:
        from .services.open_graph import is_fallback_preview_image

        for candidate in [self.thumbnail_image_url, self.auto_thumbnail_url, self.og_image_url]:
            if not candidate or is_fallback_preview_image(candidate):
                continue
            return candidate
        return None


class ActorImageDraftReceipt(models.Model):
    """Replay fence. No source, user or organization data is retained here."""
    draft_id = models.UUIDField(unique=True, editable=False)
    consumed_at = models.DateTimeField(auto_now_add=True)


class OrganizationImageSelection(models.Model):
    creation_operation_id = models.UUIDField(null=True,editable=False)

    class SelectionKind(models.TextChoices):
        ASSET = "asset", "Asset"
        SYSTEM_FALLBACK = "system_fallback", "System fallback"

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="organization_image_selections",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="image_selections",
    )
    selection_kind = models.CharField(max_length=20, choices=SelectionKind.choices)
    rendition_set = models.ForeignKey(
        ImageRenditionSet,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="organization_selections",
    )
    alt_text = models.CharField(max_length=500, blank=True, default="")
    public_credit = models.CharField(max_length=500, blank=True, default="")
    revision = models.PositiveIntegerField()
    status = models.CharField(max_length=8, choices=Status.choices)
    locked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="locked_organization_image_selections",
    )
    locked_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "organization", "revision"],
                name="img_sel_tenant_org_rev_uniq",
            ),
            models.UniqueConstraint(
                fields=["tenant", "organization"],
                condition=models.Q(status="active"),
                name="img_sel_one_active_per_org",
            ),
            models.UniqueConstraint(fields=["organization"],condition=models.Q(status="active"),name="img_sel_one_active_canonical"),
            models.CheckConstraint(
                condition=models.Q(revision__gt=0),
                name="img_sel_revision_gt_0",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        selection_kind="asset",
                        rendition_set__isnull=False,
                    )
                    | models.Q(
                        selection_kind="system_fallback",
                        rendition_set__isnull=True,
                    )
                ),
                name="img_sel_kind_rset_xor",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(selection_kind="asset")
                    | ~models.Q(alt_text="")
                ),
                name="img_sel_fallback_alt_required",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors = {}

        if (
            self.tenant_id
            and self.organization_id
            and not self._historical_image_scope_valid()
        ):
            errors["organization"] = "Organization must belong to the selection tenant."

        if (
            self.tenant_id
            and self.rendition_set_id
            and self.tenant_id != self.rendition_set.tenant_id
        ):
            errors["rendition_set"] = "Rendition set must belong to the selection tenant."

        if self.selection_kind == self.SelectionKind.ASSET and not self.rendition_set_id:
            errors["rendition_set"] = "Asset selections require a rendition set."
        elif (
            self.selection_kind == self.SelectionKind.SYSTEM_FALLBACK
            and self.rendition_set_id
        ):
            errors["rendition_set"] = "System fallback selections cannot have a rendition set."

        if self.alt_text is None:
            errors["alt_text"] = "Alt text cannot be null."
        elif (
            self.selection_kind == self.SelectionKind.SYSTEM_FALLBACK
            and not self.alt_text
        ):
            errors["alt_text"] = "System fallback alt text cannot be empty."
        elif self.alt_text and not self.alt_text.strip():
            errors["alt_text"] = "Alt text cannot contain only whitespace."
        if self.public_credit and not self.public_credit.strip():
            errors["public_credit"] = "Public credit cannot contain only whitespace."

        if errors:
            raise ValidationError(errors)

    def _historical_image_scope_valid(self):
        from crm.services.images.home_scope import selection_scope_valid
        if self.pk is None:
            from crm.services.images.home_access import current
            scope=current()
            if scope is not None and scope.entity.pk==self.organization_id and scope.target_tenant_id==self.tenant_id:return True
        return selection_scope_valid(self)

    def __str__(self) -> str:
        return (
            f"OrganizationImageSelection #{self.pk or 'new'} "
            f"(organization {self.organization_id}, revision {self.revision})"
        )


class OrganizationImageRelease(models.Model):
    KEY_SCHEMA_VERSION = 1

    release_id = models.UUIDField(unique=True, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name="organization_image_releases",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        related_name="image_releases",
    )
    selection = models.ForeignKey(
        OrganizationImageSelection,
        on_delete=models.PROTECT,
        related_name="public_releases",
    )
    selection_revision_snapshot = models.PositiveIntegerField()
    rendition_set = models.ForeignKey(
        ImageRenditionSet,
        on_delete=models.PROTECT,
        related_name="organization_image_releases",
    )
    key_schema_version = models.PositiveSmallIntegerField(default=KEY_SCHEMA_VERSION)
    created_at = models.DateTimeField(auto_now_add=True)

    _base_objects = ImmutableImageReleaseManager()
    objects = ImmutableImageReleaseManager()

    class Meta:
        base_manager_name = "_base_objects"
        default_manager_name = "objects"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(key_schema_version=1),
                name="img_release_key_schema_v1",
            ),
            models.CheckConstraint(
                condition=models.Q(selection_revision_snapshot__gt=0),
                name="img_release_selection_rev_gt_0",
            ),
            models.UniqueConstraint(
                fields=["selection"],
                name="img_release_selection_uniq",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors = {}
        try:
            release_id = uuid.UUID(str(self.release_id))
        except (AttributeError, TypeError, ValueError):
            errors["release_id"] = "Release ID must be a valid UUIDv4."
        else:
            if release_id.version != 4:
                errors["release_id"] = "Release ID must be UUIDv4."

        if self.selection_id:
            if self.selection_revision_snapshot != self.selection.revision:
                errors["selection_revision_snapshot"] = (
                    "Release selection revision snapshot must match the selection revision."
                )
            if self.tenant_id and self.selection.tenant_id != self.tenant_id:
                errors["tenant"] = "Release tenant must match the selection tenant."
            if (
                self.organization_id
                and self.selection.organization_id != self.organization_id
            ):
                errors["organization"] = (
                    "Release organization must match the selection organization."
                )
            if (
                self.rendition_set_id
                and self.selection.rendition_set_id != self.rendition_set_id
            ):
                errors["rendition_set"] = (
                    "Release rendition set must match the selection rendition set."
                )
            if (
                self.selection.selection_kind
                != OrganizationImageSelection.SelectionKind.ASSET
            ):
                errors["selection"] = "Only asset selections can have public releases."

        if self.rendition_set_id and self.tenant_id:
            if self.rendition_set.tenant_id != self.tenant_id:
                errors["rendition_set"] = (
                    "Release rendition set must belong to the release tenant."
                )

        if self.organization_id and self.tenant_id:
            from crm.services.images.home_scope import selection_scope_valid
            if not self.selection_id or not selection_scope_valid(self.selection,self.organization):
                errors["organization"] = (
                    "Release organization must belong to the release tenant."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        raise ImmutableImageReleaseError(
            "Public image releases must be created through the aggregate service."
        )

    def delete(self, *args, **kwargs):
        raise ImmutableImageReleaseError("Public image releases cannot be deleted.")

    def __str__(self) -> str:
        return f"OrganizationImageRelease {self.release_id}"


class OrganizationImageReleaseRendition(models.Model):
    release = models.ForeignKey(
        OrganizationImageRelease,
        on_delete=models.PROTECT,
        related_name="renditions",
    )
    rendition = models.ForeignKey(
        ImageRendition,
        on_delete=models.PROTECT,
        related_name="public_release_mappings",
    )
    variant = models.CharField(max_length=12, choices=ImageRendition.Variant.choices)
    output_format = models.CharField(
        max_length=8,
        choices=ImageRendition.OutputFormat.choices,
    )
    artifact_storage_key_snapshot = models.CharField(
        max_length=1024,
        validators=[validate_storage_key],
    )
    artifact_checksum_sha256_snapshot = models.CharField(
        max_length=64,
        validators=[validate_sha256],
    )
    public_storage_key = models.CharField(
        max_length=1024,
        unique=True,
        validators=[validate_storage_key],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    _base_objects = ImmutableImageReleaseManager()
    objects = ImmutableImageReleaseManager()

    class Meta:
        base_manager_name = "_base_objects"
        default_manager_name = "objects"
        constraints = [
            models.UniqueConstraint(
                fields=["release", "variant"],
                name="img_rel_rend_release_variant_uniq",
            ),
            models.UniqueConstraint(
                fields=["release", "rendition"],
                name="img_rel_rend_release_rendition_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(variant__in=["square", "landscape", "share"]),
                name="img_rel_rend_variant_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(output_format__in=["jpeg", "png", "webp"]),
                name="img_rel_rend_format_valid",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(artifact_storage_key_snapshot="")
                    & ~models.Q(artifact_checksum_sha256_snapshot="")
                    & ~models.Q(public_storage_key="")
                ),
                name="img_rel_rend_required_text",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors = {}
        if self.release_id and self.rendition_id:
            if self.rendition.tenant_id != self.release.tenant_id:
                errors["rendition"] = (
                    "Rendition must belong to the release tenant."
                )
            if self.rendition.rendition_set_id != self.release.rendition_set_id:
                errors["rendition"] = (
                    "Rendition must belong to the release rendition set."
                )
            if self.variant != self.rendition.variant:
                errors["variant"] = "Variant snapshot must match the rendition."
            if self.output_format != self.rendition.output_format:
                errors["output_format"] = (
                    "Output format snapshot must match the rendition."
                )
            if self.artifact_storage_key_snapshot != self.rendition.artifact_storage_key:
                errors["artifact_storage_key_snapshot"] = (
                    "Artifact storage key snapshot must match the rendition."
                )
            if (
                self.artifact_checksum_sha256_snapshot
                != self.rendition.checksum_sha256
            ):
                errors["artifact_checksum_sha256_snapshot"] = (
                    "Artifact checksum snapshot must match the rendition."
                )

        if self.release_id and self.variant and self.output_format:
            from .services.images.releases import build_public_release_key

            try:
                expected_key = build_public_release_key(
                    self.release.release_id,
                    self.variant,
                    self.output_format,
                )
            except ValueError as error:
                errors["public_storage_key"] = str(error)
            else:
                if self.public_storage_key != expected_key:
                    errors["public_storage_key"] = (
                        "Public storage key must equal the canonical builder result."
                    )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        raise ImmutableImageReleaseError(
            "Public image release renditions must be created through the aggregate service."
        )

    def delete(self, *args, **kwargs):
        raise ImmutableImageReleaseError(
            "Public image release renditions cannot be deleted."
        )

    def __str__(self) -> str:
        return f"OrganizationImageReleaseRendition #{self.pk or 'new'} ({self.variant})"


class ImageReviewEvent(models.Model):
    class EventType(models.TextChoices):
        SELECTION_LOCKED = "selection_locked", "Selection locked"
        SELECTION_REPLACED = "selection_replaced", "Selection replaced"
        SELECTION_REMOVED_TO_FALLBACK = (
            "selection_removed_to_fallback",
            "Selection removed to fallback",
        )
        SELECTION_RESTORED = "selection_restored", "Selection restored"
        FORMAL_TAKEDOWN = "formal_takedown", "Formal takedown"

    class TakedownReason(models.TextChoices):
        RIGHTS_REQUEST = "rights_request", "Rights request"
        PRIVACY_SAFETY = "privacy_safety", "Privacy or safety"
        LEGAL_COMPLIANCE = "legal_compliance", "Legal compliance"
        EDITORIAL_POLICY = "editorial_policy", "Editorial policy"

    class SourceType(models.TextChoices):
        OFFICIAL_WEBSITE = "official_website", "Official website"
        OPEN_GRAPH = "open_graph", "Open Graph"
        WEBSITE_IMAGE = "website_image", "Website image"
        BRAVE_IMAGE_SEARCH = "brave_image_search", "Brave image search"
        UPLOAD = "upload", "Upload"
        PASTED_URL = "pasted_url", "Pasted URL"

    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.CASCADE,
        related_name="image_review_events",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="image_review_events",
    )
    selection = models.ForeignKey(
        OrganizationImageSelection,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="review_events",
    )
    rendition_set = models.ForeignKey(
        ImageRenditionSet,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="review_events",
    )
    asset = models.ForeignKey(
        ImageAsset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="review_events",
    )
    previous_selection = models.ForeignKey(
        OrganizationImageSelection,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replacement_events",
    )
    restored_from_selection = models.ForeignKey(
        OrganizationImageSelection,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="restore_events",
    )
    actor_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="image_review_events",
    )
    import_image_decision = models.OneToOneField(
        "ImportImageDecision",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="applied_review_event",
    )

    event_type = models.CharField(max_length=29, choices=EventType.choices)
    organization_id_snapshot = models.PositiveBigIntegerField()
    organization_name_snapshot = models.CharField(max_length=255)
    organization_org_number_snapshot = models.CharField(max_length=32, blank=True, default="")
    selection_id_snapshot = models.PositiveBigIntegerField()
    selection_revision_snapshot = models.PositiveIntegerField()
    selection_kind_snapshot = models.CharField(
        max_length=20,
        choices=OrganizationImageSelection.SelectionKind.choices,
    )
    rendition_set_id_snapshot = models.PositiveBigIntegerField(null=True, blank=True)
    asset_id_snapshot = models.PositiveBigIntegerField(null=True, blank=True)
    asset_checksum_sha256_snapshot = models.CharField(
        max_length=64,
        blank=True,
        default="",
        validators=[validate_sha256],
    )
    asset_validation_version_snapshot = models.CharField(max_length=64, blank=True, default="")
    previous_selection_id_snapshot = models.PositiveBigIntegerField(null=True, blank=True)
    previous_selection_revision_snapshot = models.PositiveIntegerField(null=True, blank=True)
    restored_from_selection_id_snapshot = models.PositiveBigIntegerField(
        null=True,
        blank=True,
    )
    restored_from_selection_revision_snapshot = models.PositiveIntegerField(
        null=True,
        blank=True,
    )
    actor_user_id_snapshot = models.PositiveBigIntegerField()
    actor_username_snapshot = models.CharField(max_length=255)
    alt_text_snapshot = models.CharField(max_length=500, blank=True, default="")
    public_credit_snapshot = models.CharField(max_length=500, blank=True, default="")
    source_type_snapshot = models.CharField(
        max_length=32,
        choices=SourceType.choices,
        blank=True,
        default="",
    )
    source_url_snapshot = models.URLField(max_length=2048, blank=True, default="")
    source_page_url_snapshot = models.URLField(max_length=2048, blank=True, default="")
    provider_snapshot = models.CharField(max_length=255, blank=True, default="")
    technical_warnings_snapshot = models.JSONField(
        blank=True,
        default=list,
        validators=[validate_technical_warnings],
    )
    approval_text_version_snapshot = models.CharField(max_length=64, blank=True, default="")
    approval_text_snapshot = models.TextField(blank=True, default="")
    takedown_reason_code = models.CharField(
        max_length=32,
        choices=TakedownReason.choices,
        blank=True,
        default="",
    )
    release_id_snapshot = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField()

    _base_objects = ImageReviewEventBaseManager()
    objects = ImageReviewEventManager()

    class Meta:
        base_manager_name = "_base_objects"
        default_manager_name = "objects"
        indexes = [
            models.Index(
                fields=["tenant", "organization_id_snapshot", "created_at"],
                name="img_evt_tenant_org_time_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    organization_id_snapshot__gt=0,
                    selection_id_snapshot__gt=0,
                    selection_revision_snapshot__gt=0,
                    actor_user_id_snapshot__gt=0,
                ),
                name="img_evt_required_ids_gt_0",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        event_type="selection_locked",
                        previous_selection_id_snapshot__isnull=True,
                        previous_selection_revision_snapshot__isnull=True,
                    )
                    | models.Q(
                        event_type="selection_replaced",
                        previous_selection_id_snapshot__isnull=False,
                        previous_selection_id_snapshot__gt=0,
                        previous_selection_revision_snapshot__isnull=False,
                        previous_selection_revision_snapshot__gt=0,
                    )
                    | models.Q(
                        event_type="selection_removed_to_fallback",
                        selection_kind_snapshot="system_fallback",
                        previous_selection_id_snapshot__isnull=False,
                        previous_selection_id_snapshot__gt=0,
                        previous_selection_revision_snapshot__isnull=False,
                        previous_selection_revision_snapshot__gt=0,
                    )
                    | models.Q(
                        event_type="selection_restored",
                        previous_selection_id_snapshot__isnull=False,
                        previous_selection_id_snapshot__gt=0,
                        previous_selection_revision_snapshot__isnull=False,
                        previous_selection_revision_snapshot__gt=0,
                    )
                    | models.Q(
                        event_type="formal_takedown",
                        previous_selection_id_snapshot__isnull=False,
                        previous_selection_id_snapshot__gt=0,
                        previous_selection_revision_snapshot__isnull=False,
                        previous_selection_revision_snapshot__gt=0,
                    )
                ),
                name="img_evt_previous_contract",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(
                            event_type__in=[
                                "selection_locked",
                                "selection_replaced",
                            ],
                            selection_kind_snapshot="asset",
                            rendition_set_id_snapshot__isnull=False,
                            rendition_set_id_snapshot__gt=0,
                            asset_id_snapshot__isnull=False,
                            asset_id_snapshot__gt=0,
                        )
                        & ~models.Q(asset_checksum_sha256_snapshot="")
                        & ~models.Q(asset_validation_version_snapshot="")
                        & ~models.Q(source_type_snapshot="")
                        & ~models.Q(approval_text_version_snapshot="")
                        & ~models.Q(approval_text_snapshot="")
                    )
                    | (
                        models.Q(
                            event_type="selection_restored",
                            selection_kind_snapshot="asset",
                            rendition_set_id_snapshot__isnull=False,
                            rendition_set_id_snapshot__gt=0,
                            asset_id_snapshot__isnull=False,
                            asset_id_snapshot__gt=0,
                            source_type_snapshot="",
                            source_url_snapshot="",
                            source_page_url_snapshot="",
                            provider_snapshot="",
                            technical_warnings_snapshot=[],
                            approval_text_version_snapshot="",
                            approval_text_snapshot="",
                        )
                        & ~models.Q(asset_checksum_sha256_snapshot="")
                        & ~models.Q(asset_validation_version_snapshot="")
                    )
                    | models.Q(
                        selection_kind_snapshot="system_fallback",
                        rendition_set_id_snapshot__isnull=True,
                        asset_id_snapshot__isnull=True,
                        asset_checksum_sha256_snapshot="",
                        asset_validation_version_snapshot="",
                        source_type_snapshot="",
                        source_url_snapshot="",
                        source_page_url_snapshot="",
                        provider_snapshot="",
                        technical_warnings_snapshot=[],
                        approval_text_version_snapshot="",
                        approval_text_snapshot="",
                    )
                    | (
                        models.Q(
                            event_type="formal_takedown",
                            selection_kind_snapshot="system_fallback",
                            rendition_set_id_snapshot__isnull=False,
                            rendition_set_id_snapshot__gt=0,
                            asset_id_snapshot__isnull=False,
                            asset_id_snapshot__gt=0,
                            source_type_snapshot="",
                            source_url_snapshot="",
                            source_page_url_snapshot="",
                            provider_snapshot="",
                            technical_warnings_snapshot=[],
                            approval_text_version_snapshot="",
                            approval_text_snapshot="",
                        )
                        & ~models.Q(asset_checksum_sha256_snapshot="")
                        & ~models.Q(asset_validation_version_snapshot="")
                    )
                ),
                name="img_evt_selection_kind_contract",
            ),
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(
                            event_type="formal_takedown",
                            release_id_snapshot__isnull=False,
                        )
                        & ~models.Q(takedown_reason_code="")
                    )
                    | (
                        ~models.Q(event_type="formal_takedown")
                        & models.Q(
                            release_id_snapshot__isnull=True,
                            takedown_reason_code="",
                        )
                    )
                ),
                name="img_evt_takedown_contract",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        event_type="selection_restored",
                        selection_kind_snapshot="asset",
                        restored_from_selection_id_snapshot__isnull=False,
                        restored_from_selection_id_snapshot__gt=0,
                        restored_from_selection_revision_snapshot__isnull=False,
                        restored_from_selection_revision_snapshot__gt=0,
                    )
                    | (
                        ~models.Q(event_type="selection_restored")
                        & models.Q(
                            restored_from_selection_id_snapshot__isnull=True,
                            restored_from_selection_revision_snapshot__isnull=True,
                        )
                    )
                ),
                name="img_evt_restore_contract",
            ),
            models.CheckConstraint(
                condition=models.Q(source_type_snapshot="")
                | models.Q(
                    source_type_snapshot__in=[
                        "official_website",
                        "open_graph",
                        "website_image",
                        "brave_image_search",
                        "upload",
                        "pasted_url",
                    ]
                ),
                name="img_evt_source_type_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(source_type_snapshot="", source_url_snapshot="")
                    | models.Q(source_type_snapshot="upload")
                    | models.Q(source_type_snapshot="brave_image_search")
                    | ~models.Q(source_url_snapshot="")
                ),
                name="img_evt_source_url_contract",
            ),
            models.CheckConstraint(
                condition=(
                    ~models.Q(organization_name_snapshot="")
                    & ~models.Q(actor_username_snapshot="")
                ),
                name="img_evt_required_text_not_empty",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None and self.__class__._base_objects.filter(pk=self.pk).exists():
            raise AppendOnlyEventError("Image review events cannot be updated.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyEventError("Image review events cannot be deleted.")

    def __str__(self) -> str:
        return f"ImageReviewEvent #{self.pk or 'new'} ({self.event_type})"


class Person(DomainBindingMixin):
    sharing_domain = models.ForeignKey(
        SharingDomain, null=True, blank=True, on_delete=models.PROTECT,
        related_name="persons",
    )
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="persons")

    canonical_write_stamp = models.UUIDField(default=uuid.uuid4, editable=False)
    full_name = models.CharField(max_length=255)
    title = models.CharField(max_length=255, null=True, blank=True)
    email = models.EmailField(null=True, blank=True)
    phone = models.CharField(max_length=64, null=True, blank=True)
    website_url = models.URLField(null=True, blank=True)
    instagram_url = models.URLField(null=True, blank=True)
    tiktok_url = models.URLField(null=True, blank=True)
    linkedin_url = models.URLField(null=True, blank=True)
    facebook_url = models.URLField(null=True, blank=True)
    youtube_url = models.URLField(null=True, blank=True)

    municipality = models.CharField(max_length=255, blank=True)
    note = models.TextField(null=True, blank=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name="persons")
    internal_tags = models.ManyToManyField(InternalTag, blank=True, related_name="persons")
    categories = models.ManyToManyField(Category, blank=True, related_name="persons")
    subcategories = models.ManyToManyField(Subcategory, blank=True, related_name="persons")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.full_name

    def get_public_emails(self) -> list[str]:
        return list(
            self.contacts.filter(type="EMAIL", is_public=True)
            .order_by("-is_primary", "id")
            .values_list("value", flat=True)
        )

    def get_public_phones(self) -> list[str]:
        return list(
            self.contacts.filter(type="PHONE", is_public=True)
            .order_by("-is_primary", "id")
            .values_list("value", flat=True)
        )

    def get_public_phone_contacts(self):
        return self.contacts.filter(type="PHONE", is_public=True).order_by(
            "-is_primary", "id"
        )

def _validate_assignment_domain(assignment, entity_field):
    # Structural validation only: save/update/bulk operations do not call clean.
    # Future supported writers must enforce scope, concurrency and authorization.
    errors = {}
    targets = {}
    for field in (entity_field, "tenant"):
        model = assignment._meta.get_field(field).remote_field.model
        target_id = getattr(assignment, f"{field}_id")
        target = model.objects.filter(pk=target_id).first() if target_id is not None else None
        if target is None:
            errors[field] = "Assignment target must exist."
        elif target.sharing_domain_id is None:
            errors[field] = "Assignment target must have an explicit sharing domain."
        else:
            targets[field] = target
    if len(targets) == 2 and targets[entity_field].sharing_domain_id != targets["tenant"].sharing_domain_id:
        errors["tenant"] = "Assignment targets must belong to the same sharing domain."
    if errors:
        raise ValidationError(errors)


class OrganizationTenantAssignment(AssignmentMixin):
    organization = models.ForeignKey(
        Organization, on_delete=models.PROTECT, related_name="tenant_assignments",
    )
    tenant = models.ForeignKey(
        Tenant, on_delete=models.PROTECT, related_name="organization_assignments",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        base_manager_name = "objects"
        default_manager_name = "objects"
        constraints = [models.UniqueConstraint(
            fields=["organization", "tenant"], name="org_tenant_assignment_unique",
        )]

    def clean(self):
        super().clean()
        _validate_assignment_domain(self, "organization")


class PersonTenantAssignment(AssignmentMixin):
    person = models.ForeignKey(
        Person, on_delete=models.PROTECT, related_name="tenant_assignments",
    )
    tenant = models.ForeignKey(
        Tenant, on_delete=models.PROTECT, related_name="person_assignments",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        base_manager_name = "objects"
        default_manager_name = "objects"
        constraints = [models.UniqueConstraint(
            fields=["person", "tenant"], name="person_tenant_assignment_unique",
        )]

    def clean(self):
        super().clean()
        _validate_assignment_domain(self, "person")


class OrganizationNoteOverlay(NoteOverlayMixin):
    assignment = models.OneToOneField(
        OrganizationTenantAssignment, on_delete=models.PROTECT, related_name="note_overlay",
    )

    class Meta(NoteOverlayMixin.Meta):
        abstract = False


class PersonNoteOverlay(NoteOverlayMixin):
    assignment = models.OneToOneField(
        PersonTenantAssignment, on_delete=models.PROTECT, related_name="note_overlay",
    )

    class Meta(NoteOverlayMixin.Meta):
        abstract = False


class PersonContact(models.Model):
    CONTACT_TYPES = [
        ("EMAIL", "Email"),
        ("PHONE", "Phone"),
    ]

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="person_contacts")
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="contacts")

    type = models.CharField(max_length=16, choices=CONTACT_TYPES)
    value = models.CharField(max_length=255)
    # NULL on legacy rows until an explicitly approved mapping. Never a public flag.
    comparison_key = models.CharField(max_length=255, null=True, blank=True, editable=False)
    normalized_value = models.CharField(
        max_length=16,
        null=True,
        blank=True,
        validators=[validate_e164_phone],
    )
    normalization_region = models.CharField(
        max_length=2,
        null=True,
        blank=True,
        validators=[validate_phone_region],
    )

    is_primary = models.BooleanField(default=False)
    is_public = models.BooleanField(default=False)  # til public API senere

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["tenant", "type", "value"]),
            models.Index(
                fields=["tenant", "type", "normalized_value"],
                name="pc_tenant_type_phone_idx",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["person", "type"], condition=models.Q(is_primary=True),
                name="pc_one_primary_per_type",
            ),
            models.UniqueConstraint(
                fields=["person", "type", "comparison_key"],
                condition=models.Q(comparison_key__isnull=False), name="pc_comparison_unique",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(normalized_value__isnull=True)
                    | models.Q(normalized_value__regex=r"^\+[1-9][0-9]{1,14}$")
                ),
                name="pc_normalized_phone_e164",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(normalization_region__isnull=True)
                    | models.Q(normalization_region__regex=r"^[A-Z]{2}$")
                ),
                name="pc_phone_region_format",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(normalization_region__isnull=True)
                    | models.Q(normalized_value__isnull=False)
                ),
                name="pc_phone_region_requires_norm",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(type="PHONE")
                    | (
                        models.Q(normalized_value__isnull=True)
                        & models.Q(normalization_region__isnull=True)
                    )
                ),
                name="pc_phone_identity_fields_only",
            ),
            models.UniqueConstraint(
                fields=["tenant", "person", "type", "normalized_value"],
                condition=models.Q(normalized_value__isnull=False),
                name="pc_person_type_phone_norm_uniq",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.person}: {self.type} {self.value}"


class OrganizationPerson(models.Model):
    STATUS_CHOICES = [
        ("ACTIVE", "Active"),
        ("INACTIVE", "Inactive"),
    ]

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="organization_people")
    sharing_domain = models.ForeignKey(
        SharingDomain, null=True, blank=True, on_delete=models.PROTECT,
        related_name="organization_people",
    )
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="org_people")
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="person_orgs")

    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="ACTIVE")
    publish_person = models.BooleanField(default=False)
    role = models.CharField(max_length=255, null=True, blank=True)
    title = models.CharField(max_length=255, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("tenant", "organization", "person")
        constraints = [models.UniqueConstraint(
            fields=["sharing_domain", "organization", "person"],
            condition=models.Q(sharing_domain__isnull=False), name="op_canonical_edge_unique",
        )]

    @property
    def legacy_display_title(self):
        # Only untouched legacy rows use the former global value. Explicit
        # empty titles stay empty. The 6B projection reads edge.title directly.
        return self.person.title if self.title is None and self.sharing_domain_id is None else self.title

    def __str__(self) -> str:
        return f"{self.person} @ {self.organization} ({self.status})"


class OrganizationPersonContactPublication(models.Model):
    """An explicit channel choice on one actor/person edge; absence is private."""

    organization_person = models.ForeignKey(
        OrganizationPerson, on_delete=models.CASCADE, related_name="contact_publications",
    )
    contact = models.ForeignKey(
        PersonContact, on_delete=models.PROTECT, related_name="relation_publications",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["organization_person", "contact"], name="op_contact_publication_unique",
        )]

    def clean(self):
        super().clean()
        if self.organization_person_id and self.contact_id:
            if self.organization_person.person_id != self.contact.person_id:
                raise ValidationError("Contact must belong to the linked person.")


class ContactDomainAuthority(SharingRecord):
    """One-way contact cutover evidence. No apply or activation API exists."""
    sharing_domain = models.OneToOneField(SharingDomain, on_delete=models.PROTECT)
    approval_reference = models.CharField(max_length=255)
    source_digest = models.CharField(max_length=64)
    actor_id = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)


class ContactWriteCommit(SharingRecord):
    office_only = models.BooleanField(null=True, editable=False)
    office_emails = models.JSONField(null=True, editable=False)
    operation_id = models.UUIDField(unique=True)
    transaction_id = models.PositiveBigIntegerField(default=0, editable=False)
    actor_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    assignment_id = models.PositiveBigIntegerField()
    person_id = models.PositiveBigIntegerField()
    agreement_id = models.PositiveBigIntegerField()
    before_token = models.CharField(max_length=64)
    after_token = models.CharField(max_length=64)
    organization_ids = models.JSONField(default=list)
    created_person = models.BooleanField(default=False)
    publication_confirmed = models.BooleanField(default=False)
    occurred_at = models.DateTimeField()


class ImportJob(models.Model):
    workflow_version = models.PositiveSmallIntegerField(default=1, editable=False)
    class SourceType(models.TextChoices):
        CSV = "CSV", "CSV"
        XLSX = "XLSX", "XLSX"
        GOOGLE_SHEET = "GOOGLE_SHEET", "Google Sheet"
        CHECKIN = "CHECKIN", "Checkin"
        MAILMOJO = "MAILMOJO", "Mailmojo"
        MANUAL_API = "MANUAL_API", "Manual API"

    class ImportMode(models.TextChoices):
        COMBINED = "COMBINED", "Combined"
        ORGANIZATIONS_ONLY = "ORGANIZATIONS_ONLY", "Organizations only"
        PEOPLE_ONLY = "PEOPLE_ONLY", "People only"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        UPLOADED = "UPLOADED", "Uploaded"
        PARSED = "PARSED", "Parsed"
        PREVIEW_READY = "PREVIEW_READY", "Preview ready"
        AWAITING_REVIEW = "AWAITING_REVIEW", "Awaiting review"
        COMMITTING = "COMMITTING", "Committing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"
        CANCELLED = "CANCELLED", "Cancelled"

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="import_jobs")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_import_jobs")
    source_type = models.CharField(max_length=32, choices=SourceType.choices)
    import_mode = models.CharField(max_length=32, choices=ImportMode.choices)
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.DRAFT)
    filename = models.CharField(max_length=255, blank=True)
    file = models.FileField(upload_to=import_job_upload_to, blank=True, null=True)
    summary_json = models.JSONField(default=dict, blank=True)
    config_json = models.JSONField(default=dict, blank=True)
    preview_report_file = models.FileField(upload_to=import_job_report_upload_to, blank=True, null=True)
    error_report_file = models.FileField(upload_to=import_job_report_upload_to, blank=True, null=True)
    committed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["tenant", "created_at"]),
            models.Index(fields=["tenant", "source_type"]),
        ]

    def __str__(self) -> str:
        return f"ImportJob #{self.pk or 'new'} ({self.tenant.slug})"


class ImportRow(models.Model):
    class RowStatus(models.TextChoices):
        VALID = "VALID", "Valid"
        INVALID = "INVALID", "Invalid"
        REVIEW_REQUIRED = "REVIEW_REQUIRED", "Review required"
        SKIPPED = "SKIPPED", "Skipped"
        COMMITTED = "COMMITTED", "Committed"
        COMMIT_FAILED = "COMMIT_FAILED", "Commit failed"

    class ProposedAction(models.TextChoices):
        CREATE = "CREATE", "Create"
        UPDATE = "UPDATE", "Update"
        LINK_ONLY = "LINK_ONLY", "Link only"
        SKIP = "SKIP", "Skip"

    import_job = models.ForeignKey(ImportJob, on_delete=models.CASCADE, related_name="rows")
    row_number = models.PositiveIntegerField()
    raw_payload_json = models.JSONField(default=dict, blank=True)
    normalized_payload_json = models.JSONField(default=dict, blank=True)
    detected_entities_json = models.JSONField(default=dict, blank=True)
    match_result_json = models.JSONField(default=dict, blank=True)
    ai_suggestions_json = models.JSONField(default=dict, blank=True)
    validation_errors_json = models.JSONField(default=list, blank=True)
    warnings_json = models.JSONField(default=list, blank=True)
    row_status = models.CharField(max_length=32, choices=RowStatus.choices, default=RowStatus.REVIEW_REQUIRED)
    proposed_action = models.CharField(max_length=32, choices=ProposedAction.choices, default=ProposedAction.SKIP)
    decision_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["row_number", "id"]
        unique_together = [("import_job", "row_number")]
        indexes = [
            models.Index(fields=["import_job", "row_status"]),
            models.Index(fields=["import_job", "proposed_action"]),
        ]

    def __str__(self) -> str:
        return f"ImportRow #{self.row_number} for job {self.import_job_id}"


class ImportDecision(models.Model):
    class DecisionType(models.TextChoices):
        USE_EXISTING_ORGANIZATION = "USE_EXISTING_ORGANIZATION", "Use existing organization"
        CREATE_NEW_ORGANIZATION = "CREATE_NEW_ORGANIZATION", "Create new organization"
        USE_EXISTING_PERSON = "USE_EXISTING_PERSON", "Use existing person"
        CREATE_NEW_PERSON = "CREATE_NEW_PERSON", "Create new person"
        MAP_CATEGORY = "MAP_CATEGORY", "Map category"
        MAP_SUBCATEGORY = "MAP_SUBCATEGORY", "Map subcategory"
        ACCEPT_NEW_TAG = "ACCEPT_NEW_TAG", "Accept new tag"
        ACCEPT_AI_SUGGESTION = "ACCEPT_AI_SUGGESTION", "Accept AI suggestion"
        IGNORE_AI_SUGGESTION = "IGNORE_AI_SUGGESTION", "Ignore AI suggestion"
        SKIP_ROW = "SKIP_ROW", "Skip row"

    import_row = models.ForeignKey(ImportRow, on_delete=models.CASCADE, related_name="decisions")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="import_decisions")
    decision_type = models.CharField(max_length=48, choices=DecisionType.choices)
    payload_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["import_row", "decision_type"]),
        ]

    def __str__(self) -> str:
        return f"Decision {self.get_decision_type_display()} for row {self.import_row.row_number}"


class ImportImageDecision(models.Model):
    class DecisionKind(models.TextChoices):
        KEEP_LOCKED_IMAGE = "KEEP_LOCKED_IMAGE", "Keep locked image"
        SET_APPROVED_IMAGE = "SET_APPROVED_IMAGE", "Set approved image"
        USE_APPROVED_FALLBACK = "USE_APPROVED_FALLBACK", "Use approved fallback"

    import_row = models.OneToOneField(
        ImportRow,
        on_delete=models.CASCADE,
        related_name="image_decision",
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="import_image_decisions",
    )
    decision_kind = models.CharField(max_length=24, choices=DecisionKind.choices)
    target_organization = models.ForeignKey(
        Organization,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="import_image_decisions",
    )
    expected_selection = models.ForeignKey(
        OrganizationImageSelection,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="expected_by_import_image_decisions",
    )
    expected_selection_revision = models.PositiveIntegerField(default=0)
    asset = models.ForeignKey(
        ImageAsset,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="import_image_decisions",
    )
    rendition_set = models.ForeignKey(
        ImageRenditionSet,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="import_image_decisions",
    )
    approved_alt_text = models.CharField(max_length=500, blank=True, default="")
    approved_public_credit = models.CharField(max_length=500, blank=True, default="")
    source_type_snapshot = models.CharField(
        max_length=32,
        choices=ImageReviewEvent.SourceType.choices,
        blank=True,
        default="",
    )
    source_url_snapshot = models.URLField(max_length=2048, blank=True, default="")
    source_page_url_snapshot = models.URLField(max_length=2048, blank=True, default="")
    provider_snapshot = models.CharField(max_length=255, blank=True, default="")
    technical_warnings_snapshot = models.JSONField(
        blank=True,
        default=list,
        validators=[validate_technical_warnings],
    )
    approval_text_version_snapshot = models.CharField(max_length=64, blank=True, default="")
    approval_text_snapshot = models.TextField(blank=True, default="")
    asset_checksum_sha256_snapshot = models.CharField(
        max_length=64,
        blank=True,
        default="",
        validators=[validate_sha256],
    )
    asset_validation_version_snapshot = models.CharField(max_length=64, blank=True, default="")
    rendition_set_snapshot = models.JSONField(blank=True, default=dict)
    rendition_set_snapshot_hash_sha256 = models.CharField(
        max_length=64,
        blank=True,
        default="",
        validators=[validate_sha256],
    )
    proposed_actor_snapshot = models.JSONField(default=dict)
    canonical_snapshot_hash_sha256 = models.CharField(max_length=64, validators=[validate_sha256])
    created_at = models.DateTimeField(auto_now_add=True)

    _base_objects = ImmutableImportImageDecisionManager()
    objects = ImmutableImportImageDecisionManager()

    class Meta:
        base_manager_name = "_base_objects"
        default_manager_name = "objects"
        indexes = [
            models.Index(fields=["import_row", "decision_kind"], name="imp_img_row_kind_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(expected_selection__isnull=True, expected_selection_revision=0)
                    | models.Q(
                        expected_selection__isnull=False,
                        expected_selection_revision__gt=0,
                    )
                ),
                name="imp_img_expected_selection_contract",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        decision_kind="SET_APPROVED_IMAGE",
                        asset__isnull=False,
                        rendition_set__isnull=False,
                    )
                    | models.Q(
                        decision_kind__in=["KEEP_LOCKED_IMAGE", "USE_APPROVED_FALLBACK"],
                        asset__isnull=True,
                        rendition_set__isnull=True,
                    )
                ),
                name="imp_img_decision_asset_xor",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(decision_kind="SET_APPROVED_IMAGE")
                    & ~models.Q(source_type_snapshot="")
                    & ~models.Q(approval_text_version_snapshot="")
                    & ~models.Q(approval_text_snapshot="")
                    & ~models.Q(asset_checksum_sha256_snapshot="")
                    & ~models.Q(asset_validation_version_snapshot="")
                    & ~models.Q(rendition_set_snapshot={})
                    & ~models.Q(rendition_set_snapshot_hash_sha256="")
                )
                | models.Q(
                    decision_kind__in=["KEEP_LOCKED_IMAGE", "USE_APPROVED_FALLBACK"],
                    source_type_snapshot="",
                    source_url_snapshot="",
                    source_page_url_snapshot="",
                    provider_snapshot="",
                    technical_warnings_snapshot=[],
                    approval_text_version_snapshot="",
                    approval_text_snapshot="",
                    asset_checksum_sha256_snapshot="",
                    asset_validation_version_snapshot="",
                    rendition_set_snapshot={},
                    rendition_set_snapshot_hash_sha256="",
                ),
                name="imp_img_approval_snapshot_contract",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(decision_kind="SET_APPROVED_IMAGE")
                    | models.Q(
                        decision_kind="KEEP_LOCKED_IMAGE",
                        approved_alt_text="",
                        approved_public_credit="",
                    )
                    | (
                        models.Q(
                            decision_kind="USE_APPROVED_FALLBACK",
                            approved_public_credit="",
                        )
                        & ~models.Q(approved_alt_text="")
                    )
                ),
                name="imp_img_presentation_contract",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors = {}
        tenant_id = self.import_row.import_job.tenant_id if self.import_row_id else None
        if self.target_organization_id and self.target_organization.tenant_id != tenant_id:
            errors["target_organization"] = "Target organization must belong to the import tenant."
        if self.expected_selection_id:
            if self.expected_selection.tenant_id != tenant_id:
                errors["expected_selection"] = "Expected selection must belong to the import tenant."
            if (
                self.target_organization_id
                and self.expected_selection.organization_id != self.target_organization_id
            ):
                errors["expected_selection"] = "Expected selection must belong to the target organization."
            if self.expected_selection.revision != self.expected_selection_revision:
                errors["expected_selection_revision"] = "Expected revision must match the selection."
        if self.asset_id and self.asset.tenant_id != tenant_id:
            errors["asset"] = "Asset must belong to the import tenant."
        if self.rendition_set_id:
            if self.rendition_set.tenant_id != tenant_id:
                errors["rendition_set"] = "Rendition set must belong to the import tenant."
            if self.asset_id and self.rendition_set.asset_id != self.asset_id:
                errors["rendition_set"] = "Rendition set must belong to the approved asset."
        if self.decision_kind == self.DecisionKind.USE_APPROVED_FALLBACK and not self.approved_alt_text.strip():
            errors["approved_alt_text"] = "Approved fallback alt text cannot be empty."
        if self.decision_kind == self.DecisionKind.KEEP_LOCKED_IMAGE:
            if self.approved_alt_text:
                errors["approved_alt_text"] = "KEEP_LOCKED_IMAGE cannot change alt text."
            if self.approved_public_credit:
                errors["approved_public_credit"] = "KEEP_LOCKED_IMAGE cannot change credit."
        if (
            self.decision_kind == self.DecisionKind.USE_APPROVED_FALLBACK
            and self.approved_public_credit
        ):
            errors["approved_public_credit"] = "System fallback cannot have public credit."
        if self.canonical_snapshot_hash_sha256 and not self.proposed_actor_snapshot:
            errors["proposed_actor_snapshot"] = "The actor snapshot cannot be empty."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        raise ImmutableImportImageDecisionError(
            "Import image decisions must be created through the typed domain service."
        )

    def delete(self, *args, **kwargs):
        raise ImmutableImportImageDecisionError(
            "Import image decisions cannot be deleted after review."
        )

    def __str__(self) -> str:
        return f"Import image decision for row {self.import_row_id}: {self.decision_kind}"


class ImportCommitLog(models.Model):
    class EntityType(models.TextChoices):
        ORGANIZATION = "ORGANIZATION", "Organization"
        PERSON = "PERSON", "Person"
        PERSON_CONTACT = "PERSON_CONTACT", "Person contact"
        ORGANIZATION_PERSON = "ORGANIZATION_PERSON", "Organization person"
        TAG = "TAG", "Tag"

    class Action(models.TextChoices):
        CREATED = "CREATED", "Created"
        UPDATED = "UPDATED", "Updated"
        LINKED = "LINKED", "Linked"
        SKIPPED = "SKIPPED", "Skipped"
        FAILED = "FAILED", "Failed"

    import_job = models.ForeignKey(ImportJob, on_delete=models.CASCADE, related_name="commit_logs")
    import_row = models.ForeignKey(ImportRow, on_delete=models.SET_NULL, null=True, blank=True, related_name="commit_logs")
    entity_type = models.CharField(max_length=32, choices=EntityType.choices)
    entity_id = models.PositiveIntegerField(null=True, blank=True)
    action = models.CharField(max_length=16, choices=Action.choices)
    details_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["import_job", "action"]),
            models.Index(fields=["import_job", "entity_type"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_action_display()} {self.get_entity_type_display()} for job {self.import_job_id}"


class ExportJob(models.Model):
    class ExportType(models.TextChoices):
        SEARCH_RESULTS = "SEARCH_RESULTS", "Search results"
        ADMIN_FULL = "ADMIN_FULL", "Admin full"
        PERSONS_ONLY = "PERSONS_ONLY", "Persons only"
        ORGANIZATIONS_ONLY = "ORGANIZATIONS_ONLY", "Organizations only"

    class Format(models.TextChoices):
        CSV = "CSV", "CSV"
        XLSX = "XLSX", "XLSX"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RUNNING = "RUNNING", "Running"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name="export_jobs")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="created_export_jobs")
    export_type = models.CharField(max_length=32, choices=ExportType.choices)
    format = models.CharField(max_length=8, choices=Format.choices)
    filters_json = models.JSONField(default=dict, blank=True)
    selected_fields_json = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    file = models.FileField(upload_to=export_job_upload_to, blank=True, null=True)
    summary_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["tenant", "created_at"]),
            models.Index(fields=["tenant", "export_type"]),
        ]

    def __str__(self) -> str:
        return f"ExportJob #{self.pk or 'new'} ({self.tenant.slug})"


class LegacyDomainBackfillBatch(models.Model):
    """Operator migration receipt, not shared-user audit or assignment authority."""
    environment = models.CharField(max_length=64)
    database_identity = models.CharField(max_length=255)
    batch_id = models.CharField(max_length=64)
    request_digest = models.CharField(max_length=64)
    plan_digest = models.CharField(max_length=64)
    operator_id = models.PositiveBigIntegerField()
    code_baseline = models.CharField(max_length=40)
    manifest_path = models.TextField()
    state = models.CharField(max_length=32, default="PREPARED")
    receipt = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["environment", "database_identity", "batch_id"],
            name="legacy_domain_batch_identity_unique",
        )]


class TenantNoteCopyBatch(models.Model):
    """Operator commit evidence only; never authorizes private user access."""

    environment = models.CharField(max_length=64)
    database_identity = models.CharField(max_length=255)
    batch_id = models.CharField(max_length=64)
    request_digest = models.CharField(max_length=64)
    plan_digest = models.CharField(max_length=64)
    operator_id = models.PositiveBigIntegerField()
    code_baseline = models.CharField(max_length=40)
    manifest_path = models.TextField()
    state = models.CharField(max_length=32, default="PREPARED")
    receipt = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["environment", "database_identity", "batch_id"],
            name="tenant_note_copy_batch_unique",
        )]


# ADR-011 step 8: storage only; no admin/API registration or automatic acceptance.
class SharingAgreement(SharingRecord):
    sharing_domain = models.ForeignKey(SharingDomain, on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    # Exact approved text, with no normalization. No actual text is seeded.
    text = models.TextField()
    legal_approval_reference = models.CharField(max_length=200, blank=True, default="")
    effective_at = models.DateTimeField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta(SharingRecord.Meta):
        abstract = False
        constraints = [
            models.UniqueConstraint(fields=["sharing_domain", "version"], name="sharing_agreement_domain_version"),
            models.UniqueConstraint(fields=["sharing_domain", "effective_at"], name="sharing_agreement_domain_effective"),
            models.CheckConstraint(condition=models.Q(version__gt=0), name="sharing_agreement_version_positive"),
            models.CheckConstraint(condition=~models.Q(text=""), name="sharing_agreement_text_present"),
        ]


class SharingAgreementAcceptance(SharingRecord):
    agreement = models.ForeignKey(SharingAgreement, on_delete=models.PROTECT, related_name="acceptances")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    accepted_at = models.DateTimeField(auto_now_add=True)


class SharingAgreementRevocation(SharingRecord):
    acceptance = models.OneToOneField(SharingAgreementAcceptance, on_delete=models.PROTECT, related_name="revocation")
    # Self-revocation only in this foundation; delegated revocation is not granted.
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    revoked_at = models.DateTimeField(auto_now_add=True)


class SharingAccessAudit(SharingRecord):
    # Immutable historical IDs deliberately have no cascading/live FK semantics.
    event = models.CharField(max_length=24)
    record_id = models.PositiveBigIntegerField()
    actor_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField(null=True)
    occurred_at = models.DateTimeField()

    class Meta(SharingRecord.Meta):
        abstract = False
        constraints = [models.UniqueConstraint(fields=["event", "record_id"], name="sharing_audit_event_record")]


class ManagedProfileCommit(SharingRecord):
    classification = models.JSONField(null=True, editable=False)
    operation_id = models.UUIDField(unique=True)
    transaction_id = models.PositiveBigIntegerField(default=0, editable=False)
    actor_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField()
    assignment_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    agreement_id = models.PositiveBigIntegerField()
    entity_type = models.CharField(max_length=16)
    entity_id = models.PositiveBigIntegerField()
    before_token = models.CharField(max_length=64)
    after_token = models.CharField(max_length=64)
    occurred_at = models.DateTimeField()


class PrivateNoteAudit(SharingRecord):
    """Action evidence only. No note text or individual value hashes."""
    operation_id = models.UUIDField(unique=True)
    transaction_id = models.PositiveBigIntegerField(default=0, editable=False)
    actor_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField()
    assignment_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    agreement_id = models.PositiveBigIntegerField()
    entity_type = models.CharField(max_length=16)
    entity_id = models.PositiveBigIntegerField()
    previous_revision = models.PositiveBigIntegerField()
    revision = models.PositiveBigIntegerField()
    action = models.CharField(max_length=16)
    occurred_at = models.DateTimeField()

    class Meta(SharingRecord.Meta):
        abstract = False
        constraints = [
            models.UniqueConstraint(fields=['entity_type', 'assignment_id', 'revision'], name='note_audit_assignment_revision'),
            models.CheckConstraint(condition=models.Q(revision=models.F('previous_revision')+1), name='note_audit_next_revision'),
            models.CheckConstraint(condition=models.Q(entity_type__in=['organization', 'person']), name='note_audit_entity_type'),
            models.CheckConstraint(condition=models.Q(action__in=['set_null', 'set_text', 'delete']), name='note_audit_action'),
        ]


class CanonicalWriteAudit(SharingRecord):
    operation_id = models.UUIDField(null=True, unique=True, editable=False)
    transaction_id = models.PositiveBigIntegerField(default=0, editable=False)
    previous_write_stamp = models.UUIDField(null=True, editable=False)
    publication_confirmed = models.BooleanField(default=False, editable=False)
    # Historical snapshots; no cascade/reassociation of action evidence.
    actor_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField()
    assignment_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    agreement_id = models.PositiveBigIntegerField()
    entity_type = models.CharField(max_length=16, choices=[("organization", "Organization"), ("person", "Person")])
    entity_id = models.PositiveBigIntegerField()
    action = models.CharField(max_length=24)
    previous_revision = models.PositiveBigIntegerField()
    revision = models.PositiveBigIntegerField()
    write_stamp = models.UUIDField()
    changed_fields = models.JSONField()
    occurred_at = models.DateTimeField()

    class Meta(SharingRecord.Meta):
        abstract = False
        constraints = [
            models.UniqueConstraint(fields=["entity_type", "entity_id", "revision"], name="canonical_audit_entity_revision"),
            models.CheckConstraint(condition=models.Q(revision=models.F("previous_revision")+1), name="canonical_audit_next_revision"),
            models.CheckConstraint(condition=models.Q(entity_type__in=["organization", "person"]), name="canonical_audit_entity_type"),
            models.CheckConstraint(condition=models.Q(action__in=["edit_shared_core", "edit_published_core", "publish"]), name="canonical_audit_action"),
        ]


class AccessManagementGrant(SharingRecord):
    """Explicit central appointment; never derived from a Django/tenant role."""
    class Action(models.TextChoices):
        MANAGE_TENANT_MEMBERSHIPS = "manage_tenant_memberships", "Administrere medlemskap"
        PUBLISH_SHARING_AGREEMENT = "publish_sharing_agreement", "Publisere delingsavtale"

    request_id = models.UUIDField(unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    sharing_domain = models.ForeignKey(SharingDomain, on_delete=models.PROTECT)
    tenant = models.ForeignKey(Tenant, null=True, blank=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=32, choices=Action.choices)
    appointed_by_id = models.PositiveBigIntegerField()
    mandate_reference = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta(SharingRecord.Meta):
        abstract = False
        constraints = [models.CheckConstraint(condition=(
            models.Q(action="manage_tenant_memberships", tenant__isnull=False)
            | models.Q(action="publish_sharing_agreement", tenant__isnull=True)
        ), name="access_grant_exact_scope")]


class AccessManagementGrantRevocation(SharingRecord):
    grant = models.OneToOneField(AccessManagementGrant, on_delete=models.PROTECT, related_name="revocation")
    actor_id = models.PositiveBigIntegerField()
    mandate_reference = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)


class MembershipManagementAudit(SharingRecord):
    actor_id = models.PositiveBigIntegerField()
    target_user_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    grant_id = models.PositiveBigIntegerField()
    previous_role = models.CharField(max_length=24, null=True)
    role = models.CharField(max_length=24)
    previous_active = models.BooleanField(null=True)
    is_active = models.BooleanField()
    occurred_at = models.DateTimeField()


class OrganizationImageHome(models.Model):
    """Current future-write scope only. Historical image identities never move."""
    organization = models.OneToOneField(Organization, on_delete=models.PROTECT, related_name='image_home')
    assignment = models.OneToOneField(OrganizationTenantAssignment, on_delete=models.PROTECT, related_name='image_home')
    revision = models.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(revision__gt=0), name='image_home_revision_positive')]


class ImageHomeAudit(SharingRecord):
    operation_id = models.UUIDField(unique=True)
    transaction_id = models.PositiveBigIntegerField(default=0, editable=False)
    actor_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField()
    assignment_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    agreement_id = models.PositiveBigIntegerField()
    organization_id = models.PositiveBigIntegerField()
    previous_home_assignment_id = models.PositiveBigIntegerField(null=True)
    home_assignment_id = models.PositiveBigIntegerField()
    home_tenant_id = models.PositiveBigIntegerField()
    previous_revision = models.PositiveBigIntegerField()
    revision = models.PositiveBigIntegerField()
    action = models.CharField(max_length=16)
    confirmed = models.BooleanField(default=False)
    approval_reference = models.CharField(max_length=200, blank=True)
    code_baseline = models.CharField(max_length=40, blank=True)
    occurred_at = models.DateTimeField()

    class Meta(SharingRecord.Meta):
        abstract = False
        constraints = [
            models.UniqueConstraint(fields=['organization_id','revision'], name='image_home_audit_revision'),
            models.CheckConstraint(condition=models.Q(revision=models.F('previous_revision')+1), name='image_home_audit_next_revision'),
            models.CheckConstraint(condition=models.Q(action__in=['establish','create','transfer']), name='image_home_audit_action'),
        ]


class CanonicalAssignmentAudit(SharingRecord):
    """Narrow creation/add-to-own evidence, not a general migration platform."""
    operation_id = models.UUIDField(unique=True)
    transaction_id = models.PositiveBigIntegerField(default=0, editable=False)
    actor_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField()
    assignment_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    agreement_id = models.PositiveBigIntegerField()
    entity_type = models.CharField(max_length=16)
    entity_id = models.PositiveBigIntegerField()
    action = models.CharField(max_length=24)
    tenant_ids = models.JSONField(default=list)
    home_assignment_id = models.PositiveBigIntegerField(null=True)
    expected_write_stamp = models.UUIDField(null=True)
    occurred_at = models.DateTimeField()

    class Meta(SharingRecord.Meta):
        abstract = False
        constraints = [
            models.CheckConstraint(condition=models.Q(entity_type__in=['organization','person']), name='assignment_audit_entity_type'),
            models.CheckConstraint(condition=(models.Q(action='create_organization',entity_type='organization',home_assignment_id__isnull=False,expected_write_stamp__isnull=True) | models.Q(action='add_to_own_tenant',home_assignment_id__isnull=True,expected_write_stamp__isnull=False)), name='assignment_audit_action_scope'),
        ]

class ManagedImageWriteAudit(SharingRecord):
    """Current sharing authorization for image commands; no private image payload."""
    operation_id = models.UUIDField(unique=True)
    transaction_id = models.PositiveBigIntegerField(default=0, editable=False)
    actor_id = models.PositiveBigIntegerField()
    tenant_id = models.PositiveBigIntegerField()
    assignment_id = models.PositiveBigIntegerField()
    sharing_domain_id = models.PositiveBigIntegerField()
    agreement_id = models.PositiveBigIntegerField()
    organization_id = models.PositiveBigIntegerField()
    home_revision = models.PositiveBigIntegerField()
    action = models.CharField(max_length=16)
    target_tenant_id = models.PositiveBigIntegerField()
    previous_selection_id = models.PositiveBigIntegerField(null=True)
    selection_id = models.PositiveBigIntegerField()
    selection_revision = models.PositiveBigIntegerField()
    release_id = models.UUIDField(null=True)
    occurred_at = models.DateTimeField()
    class Meta(SharingRecord.Meta):
        constraints = [
            models.CheckConstraint(condition=models.Q(action__in=['approve','complete','fallback','restore','takedown']),name='managed_image_audit_action'),
            models.CheckConstraint(condition=models.Q(home_revision__gt=0,selection_id__gt=0,selection_revision__gt=0),name='managed_image_audit_revision_positive'),
        ]

# Global reference models use string CRM scope only in their immutable receipts.
from .place_models import Place, PlaceSourceIdentity, GlobalPlaceGrant, GlobalPlaceGrantRevocation, PlaceChange
from .place_models import OrganizationPlace, PersonPlace, PlaceRelationCommit, PlaceDomainAuthority
from .place_models import GeographicTenantRuleSet, GeographicTenantRule, GeographicRuleChange

# ADR-013 private persistent import history; legacy jobs remain workflow version 1.
from .import_v2_models import ImportFileSnapshot
from .import_v2_models import ImportDraftState, ImportDraftRevision
from .import_v2_models import ImportAnalysisAttempt, ImportAnalysisResult, ImportAnalysisRun, ImportAnalysisTask, ImportImageRenewal, ImportImagePreparation, ImportPreparedImageApproval
from .import_v2_models import ImportReviewRevision
from .import_v2_models import ImportCompletion, ImportDelivery


class OrganizationArchiveEvent(SharingRecord):
    """Local worklist state. Assignments, image home and contact edges stay intact."""
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="archive_events")
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    operation_id = models.UUIDField(unique=True)
    archived = models.BooleanField()
    unpublished = models.BooleanField(default=False)
    basis = models.CharField(max_length=64)
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta(SharingRecord.Meta):
        indexes = [
            models.Index(fields=["tenant", "organization", "-id"], name="actor_archive_latest"),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(unpublished=False) | models.Q(archived=True),
                                   name="only_archive_can_unpublish"),
        ]
from .import_v2_models import ImportInactivityNotice, ImportErasureReceipt, ImportOriginal, ImportRenditions
from .import_v2_models import ImportSearchSelection, ImportSearchAttempt, ImportOfficialLookup, ImportRegistrySearch, ImportSiteSearch
from .import_v2_models import BraveTrialReservation
from .import_v2_models import ImportModelBudget, ImportModelOffer
