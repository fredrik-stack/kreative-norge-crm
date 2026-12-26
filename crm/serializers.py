import phonenumbers

from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from django.conf import settings
from django.db import transaction

from .permissions import get_user_tenant_role
from .models import (
    Tenant,
    TenantMembership,
    Tag,
    InternalTag,
    Category,
    Subcategory,
    Organization,
    Person,
    OrganizationPerson,
    PersonContact,
    ImportJob,
    ImportRow,
    ImportDecision,
    ImportCommitLog,
    ExportJob,
)
from .services.person_contacts import sync_person_fields_to_primary_contacts, sync_primary_contact_to_person
from .services.phone_writes import (
    PhoneWriteValidationError,
    phone_country_calling_code_hint,
    phone_dial_uri,
    prepare_phone_write,
)


def _phone_error(field_name: str, error: PhoneWriteValidationError):
    raise serializers.ValidationError(
        {field_name: serializers.ErrorDetail(str(error), code=error.reason_code.value)}
    )


class TenantMembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantMembership
        fields = ["id", "tenant", "user", "role", "created_at", "updated_at"]
        read_only_fields = fields


class TenantSerializer(serializers.ModelSerializer):
    image_asset_feature_enabled = serializers.SerializerMethodField()

    def get_image_asset_feature_enabled(self, obj):
        return settings.IMAGE_ASSET_FEATURE_ENABLED

    current_user_role = serializers.SerializerMethodField()

    def get_current_user_role(self, obj):
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return None
        membership = getattr(obj, "_current_user_membership", None)
        if membership is not None and not settings.STRICT_TENANT_ACCESS_ENABLED:
            return membership.role
        return get_user_tenant_role(request.user, obj.id)

    class Meta:
        model = Tenant
        fields = [
            "id",
            "name",
            "slug",
            "default_phone_region",
            "created_at",
            "current_user_role",
            "image_asset_feature_enabled",
        ]
        read_only_fields = ["default_phone_region"]


class TagSerializer(serializers.ModelSerializer):
    def validate_name(self, value):
        tenant_id = self._get_effective_tenant_id()
        normalized = value.strip()
        if tenant_id is not None:
          qs = Tag.objects.filter(tenant_id=tenant_id, name=normalized)
          if self.instance is not None:
              qs = qs.exclude(pk=self.instance.pk)
          if qs.exists():
              raise serializers.ValidationError("Tag with this name already exists for this tenant.")
        return normalized

    def _get_effective_tenant_id(self):
        if self.instance is not None:
            return self.instance.tenant_id
        tenant = self.initial_data.get("tenant") if hasattr(self, "initial_data") else None
        if tenant:
            return int(tenant)
        view = self.context.get("view")
        if view is not None:
            tenant_id = view.kwargs.get("tenant_id")
            if tenant_id is not None:
                return int(tenant_id)
        return None

    class Meta:
        model = Tag
        fields = ["id", "tenant", "name", "slug", "created_at"]
        read_only_fields = ["tenant", "slug", "created_at"]


class InternalTagSerializer(serializers.ModelSerializer):
    class Meta:
        model = InternalTag
        fields = ["id", "name", "slug"]
        read_only_fields = fields


class InternalTagsMixin(serializers.ModelSerializer):
    internal_tags = serializers.SerializerMethodField()
    internal_tag_names = serializers.ListField(
        child=serializers.CharField(max_length=64, allow_blank=False),
        required=False, write_only=True,
    )

    def _internal_tenant(self):
        if not hasattr(self, "_internal_tenant_cache"):
            from .permissions import legacy_internal_tag_access
            view = self.context.get("view")
            request = self.context.get("request")
            value = view.kwargs.get("tenant_id") if view else None
            tenant_id = int(value) if value is not None else None
            self._internal_tenant_cache = tenant_id if request and legacy_internal_tag_access(request.user, tenant_id) else None
        return self._internal_tenant_cache

    def get_internal_tags(self, obj):
        if self._internal_tenant() != obj.tenant_id:
            return []
        tags = getattr(obj, "_editor_internal_tags", None)
        if tags is None:
            tags = obj.internal_tags.filter(tenant_id=obj.tenant_id)
        return InternalTagSerializer(tags, many=True).data

    def validate(self, attrs):
        if "internal_tag_ids" in getattr(self, "initial_data", {}):
            raise serializers.ValidationError({"internal_tag_names": "Use names within the route tenant, not tag IDs."})
        return super().validate(attrs)

    def _save_internal_tags(self, obj, names):
        if names is None:
            return
        if self._internal_tenant() != obj.tenant_id:
            raise PermissionDenied("Aktiv tilgang til dette Musikkontoret kreves for interne tags.")
        tags = [InternalTag.objects.get_or_create(tenant_id=obj.tenant_id, name=name)[0]
                for name in dict.fromkeys(names)]
        obj.internal_tags.set(tags)
        if hasattr(obj, "_editor_internal_tags"):
            del obj._editor_internal_tags

    def create(self, validated_data):
        names = validated_data.pop("internal_tag_names", None)
        with transaction.atomic():
            obj = super().create(validated_data)
            self._save_internal_tags(obj, names)
            return obj

    def update(self, instance, validated_data):
        names = validated_data.pop("internal_tag_names", None)
        with transaction.atomic():
            obj = super().update(instance, validated_data)
            self._save_internal_tags(obj, names)
            return obj


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "created_at"]
        read_only_fields = ["slug", "created_at"]


class SubcategorySerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(),
        source="category",
        write_only=True,
        required=False,
    )

    class Meta:
        model = Subcategory
        fields = ["id", "name", "slug", "created_at", "category", "category_id"]
        read_only_fields = ["slug", "created_at"]


class OrganizationListSerializer(serializers.ListSerializer):
    def to_representation(self, data):
        if settings.PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED:
            from .services.images.projection import project_public_image_catalog
            data = list(data.all() if hasattr(data, "all") else data)
            self.child._editor_image_projection_cache = project_public_image_catalog(data, for_editor=True)
        return super().to_representation(data)


class OrganizationSerializer(InternalTagsMixin):
    phone_dial_uri = serializers.SerializerMethodField()
    phone_country_calling_code_hint = serializers.SerializerMethodField()
    phone_region = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=2,
    )
    phone_region_used = serializers.CharField(
        source="phone_normalization_region",
        read_only=True,
        allow_null=True,
    )
    active_people = serializers.SerializerMethodField()
    primary_link = serializers.SerializerMethodField()
    primary_link_field = serializers.SerializerMethodField()
    preview_image_url = serializers.SerializerMethodField()
    preview_image_kind = serializers.SerializerMethodField()
    image_asset_feature_enabled = serializers.SerializerMethodField()
    tags = TagSerializer(many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.all(),
        write_only=True,
        source="tags",
        required=False,
    )
    categories = CategorySerializer(many=True, read_only=True)
    category_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Category.objects.all(),
        write_only=True,
        source="categories",
        required=False,
    )
    subcategories = SubcategorySerializer(many=True, read_only=True)
    subcategory_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Subcategory.objects.select_related("category").all(),
        write_only=True,
        source="subcategories",
        required=False,
    )

    class Meta:
        list_serializer_class = OrganizationListSerializer
        model = Organization
        fields = [
            "id",
            "tenant",
            "name",
            "org_number",
            "email",
            "phone",
            "phone_region",
            "phone_region_used",
            "phone_dial_uri",
            "phone_country_calling_code_hint",
            "municipalities",
            "note",
            "description",
            "is_published",
            "publish_phone",
            "website_url",
            "facebook_url",
            "instagram_url",
            "tiktok_url",
            "linkedin_url",
            "youtube_url",
            "og_title",
            "og_description",
            "og_image_url",
            "thumbnail_image_url",
            "auto_thumbnail_url",
            "og_last_fetched_at",
            "primary_link",
            "primary_link_field",
            "preview_image_url",
            "preview_image_kind",
            "image_asset_feature_enabled",
            "tags",
            "tag_ids",
            "internal_tags",
            "internal_tag_names",
            "categories",
            "category_ids",
            "subcategories",
            "subcategory_ids",
            "created_at",
            "updated_at",
            "active_people",
        ]
        read_only_fields = [
            "tenant",
            "og_title",
            "og_description",
            "og_image_url",
            "thumbnail_image_url",
            "auto_thumbnail_url",
            "og_last_fetched_at",
        ]

    def get_image_asset_feature_enabled(self, obj):
        return settings.IMAGE_ASSET_FEATURE_ENABLED

    def get_phone_dial_uri(self, obj) -> str | None:
        return phone_dial_uri(obj.phone_normalized)

    def get_phone_country_calling_code_hint(self, obj) -> str | None:
        return phone_country_calling_code_hint(
            normalization_region=obj.phone_normalization_region,
            default_region=obj.tenant.default_phone_region,
        )

    @transaction.atomic
    def create(self, validated_data):
        from .services.organization_archive import archived_match
        tenant_id = validated_data.get("tenant_id") or getattr(validated_data.get("tenant"), "pk", None)
        if tenant_id:
            Tenant.objects.select_for_update().get(pk=tenant_id)
            if archived_match(tenant_id, validated_data.get("name"), validated_data.get("org_number")):
                raise serializers.ValidationError({"name": "Kontroller arkivet før du oppretter aktøren."})
        return super().create(validated_data)

    @transaction.atomic
    def update(self, instance, validated_data):
        from .services.organization_archive import archived_ids
        actor = Organization.objects.select_for_update().get(pk=instance.pk)
        if archived_ids(actor.tenant_id).filter(organization_id=actor.pk).exists():
            raise serializers.ValidationError({"name": "Gjenopprett aktøren i arkivet først."})
        return super().update(actor, validated_data)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        phone_region = attrs.pop("phone_region", None)
        phone_supplied = "phone" in attrs
        phone_changed = phone_supplied and (
            self.instance is None or attrs["phone"] != self.instance.phone
        )
        if phone_changed:
            try:
                identity = prepare_phone_write(attrs["phone"], region=phone_region)
            except PhoneWriteValidationError as error:
                _phone_error("phone", error)
            attrs["phone"] = identity.raw_value
            attrs["phone_normalized"] = identity.normalized_value
            attrs["phone_normalization_region"] = identity.normalization_region
        tenant_id = self._get_effective_tenant_id()
        tags = attrs.get("tags")
        categories = attrs.get("categories")
        subcategories = attrs.get("subcategories")
        if tenant_id is not None and tags is not None:
            invalid = [tag.name for tag in tags if tag.tenant_id != tenant_id]
            if invalid:
                raise serializers.ValidationError(
                    {"tag_ids": ["All tags must belong to the same tenant as the route."]}
                )

        category_set = set(categories) if categories is not None else set(getattr(self.instance, "categories", []).all() if self.instance else [])
        subcategory_set = set(subcategories) if subcategories is not None else set(getattr(self.instance, "subcategories", []).all() if self.instance else [])

        inferred_categories = {subcategory.category for subcategory in subcategory_set}
        if category_set and inferred_categories and not inferred_categories.issubset(category_set):
            raise serializers.ValidationError(
                {"subcategory_ids": ["Selected underkategorier must belong to the selected hovedkategori."]}
            )

        if categories is not None or subcategories is not None:
            attrs["categories"] = list(category_set | inferred_categories)
        return attrs

    def _get_effective_tenant_id(self):
        if self.instance is not None:
            return self.instance.tenant_id
        tenant = self.initial_data.get("tenant") if hasattr(self, "initial_data") else None
        if tenant:
            return int(tenant)
        view = self.context.get("view")
        if view is not None:
            tenant_id = view.kwargs.get("tenant_id")
            if tenant_id is not None:
                return int(tenant_id)
        return None

    def get_active_people(self, obj):
        qs = getattr(obj, "_editor_active_people", None)
        if qs is None:
            qs = obj.org_people.filter(status="ACTIVE").select_related("person").order_by("person__full_name")
        return OrganizationPersonNestedSerializer(qs, many=True).data

    def get_primary_link(self, obj):
        return obj.get_primary_link()

    def get_primary_link_field(self, obj):
        return obj.get_primary_link_field()

    def _editor_image(self, obj):
        from .services.images.projection import project_public_image
        cache = getattr(self, "_editor_image_projection_cache", None)
        if cache is None:
            cache = self._editor_image_projection_cache = {}
        if obj.pk not in cache:
            cache[obj.pk] = project_public_image(obj, for_editor=True)
        return cache[obj.pk].projection

    def get_preview_image_url(self, obj):
        if settings.PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED:
            return self._editor_image(obj).square.url
        return obj.get_preview_image_url()

    def get_preview_image_kind(self, obj):
        if settings.PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED:
            return self._editor_image(obj).kind
        return "legacy" if obj.get_preview_image_url() else "system_fallback"

class PersonContactSerializer(serializers.ModelSerializer):
    phone_dial_uri = serializers.SerializerMethodField()
    phone_country_calling_code_hint = serializers.SerializerMethodField()
    phone_region = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=2,
    )
    phone_region_used = serializers.CharField(
        source="normalization_region",
        read_only=True,
        allow_null=True,
    )

    def validate(self, attrs):
        attrs = super().validate(attrs)

        phone_region = attrs.pop("phone_region", None)
        tenant_id = self._get_effective_tenant_id(attrs)
        person = attrs.get("person") or getattr(self.instance, "person", None)
        contact_type = attrs.get("type") or getattr(self.instance, "type", None)
        is_primary = attrs.get("is_primary")
        if is_primary is None and self.instance is not None:
            is_primary = self.instance.is_primary

        if person is not None and tenant_id is not None and person.tenant_id != tenant_id:
            raise serializers.ValidationError(
                {"person": ["Person must belong to the same tenant as the route."]}
            )

        if person is not None and contact_type and is_primary:
            qs = PersonContact.objects.filter(
                tenant_id=tenant_id or person.tenant_id,
                person=person,
                type=contact_type,
                is_primary=True,
            )
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {
                        "is_primary": [
                            "Only one primary contact is allowed per person and contact type."
                        ]
                    }
                )

        effective_type = contact_type
        value_supplied = "value" in attrs
        type_changed = self.instance is not None and "type" in attrs and attrs["type"] != self.instance.type
        value_changed = value_supplied and (
            self.instance is None or attrs["value"] != self.instance.value
        )
        if effective_type == "PHONE" and (self.instance is None or value_changed or type_changed):
            effective_value = attrs.get("value", getattr(self.instance, "value", None))
            try:
                identity = prepare_phone_write(effective_value, region=phone_region)
            except PhoneWriteValidationError as error:
                _phone_error("value", error)
            if identity.raw_value is None:
                raise serializers.ValidationError({"value": "Kontaktverdi er påkrevd."})
            attrs["value"] = identity.raw_value
            attrs["normalized_value"] = identity.normalized_value
            attrs["normalization_region"] = identity.normalization_region
            duplicate_identity = PersonContact.objects.filter(
                tenant_id=tenant_id or person.tenant_id,
                person=person,
                type="PHONE",
                normalized_value=identity.normalized_value,
            )
            if self.instance is not None:
                duplicate_identity = duplicate_identity.exclude(pk=self.instance.pk)
            if duplicate_identity.exists():
                raise serializers.ValidationError(
                    {"value": "Telefonnummeret finnes allerede på denne personen."}
                )
        elif effective_type != "PHONE" and (self.instance is None or type_changed):
            attrs["normalized_value"] = None
            attrs["normalization_region"] = None

        return attrs

    def _get_effective_tenant_id(self, attrs):
        if "tenant" in attrs and attrs["tenant"] is not None:
            return attrs["tenant"].id if hasattr(attrs["tenant"], "id") else attrs["tenant"]
        if self.instance is not None:
            return self.instance.tenant_id
        view = self.context.get("view")
        if view is not None:
            tenant_id = view.kwargs.get("tenant_id")
            if tenant_id is not None:
                return int(tenant_id)
        return None

    class Meta:
        model = PersonContact
        # DRF's generated validator treats the conditional primary constraint
        # as unconditional. validate() checks it only for a primary channel;
        # PostgreSQL remains the concurrent-write authority.
        validators = []
        fields = [
            "id",
            "tenant",
            "person",
            "type",
            "value",
            "phone_region",
            "phone_region_used",
            "phone_dial_uri",
            "phone_country_calling_code_hint",
            "is_primary",
            "is_public",
            "created_at",
        ]
        read_only_fields = ["tenant", "created_at"]

    def get_phone_dial_uri(self, obj) -> str | None:
        if obj.type != "PHONE":
            return None
        return phone_dial_uri(obj.normalized_value)

    def get_phone_country_calling_code_hint(self, obj) -> str | None:
        if obj.type != "PHONE":
            return None
        return phone_country_calling_code_hint(
            normalization_region=obj.normalization_region,
            default_region=obj.tenant.default_phone_region,
        )

    def create(self, validated_data):
        with transaction.atomic():
            contact = super().create(validated_data)
            sync_primary_contact_to_person(contact)
        return contact

    def update(self, instance, validated_data):
        with transaction.atomic():
            contact = super().update(instance, validated_data)
            sync_primary_contact_to_person(contact)
        return contact


class PublicPersonContactSerializer(serializers.ModelSerializer):
    phone_dial_uri = serializers.SerializerMethodField()

    class Meta:
        model = PersonContact
        fields = ["id", "type", "value", "phone_dial_uri", "is_primary"]

    def get_phone_dial_uri(self, obj) -> str | None:
        if obj.type != "PHONE":
            return None
        return phone_dial_uri(obj.normalized_value)


class PersonForOrganizationSerializer(serializers.ModelSerializer):
    public_contacts = serializers.SerializerMethodField()

    class Meta:
        model = Person
        fields = ["id", "full_name", "title", "municipality", "public_contacts"]

    def get_public_contacts(self, obj):
        qs = getattr(obj, "_editor_public_contacts", None)
        if qs is None:
            qs = obj.contacts.filter(is_public=True).order_by("-is_primary", "type", "value")
        return PublicPersonContactSerializer(qs, many=True).data


class RelationTitleChange(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)
    organization = serializers.IntegerField(min_value=1)
    previous_title = serializers.CharField(max_length=255, allow_blank=True, allow_null=True, trim_whitespace=False)
    previous_role = serializers.CharField(max_length=255, allow_blank=True, allow_null=True, trim_whitespace=False)
    title = serializers.CharField(max_length=255, allow_blank=True, required=False)
    role = serializers.CharField(max_length=255, allow_blank=True, required=False)
    confirmed_public = serializers.BooleanField()

    def validate(self, attrs):
        # A parent PATCH makes DRF treat nested required fields as optional.
        required = {"id", "organization", "previous_title", "previous_role", "confirmed_public"}
        if not required.issubset(attrs) or not {"role", "title"}.intersection(attrs):
            raise serializers.ValidationError("Velg en konkret aktørkobling og endring.")
        return attrs


def update_relation_titles(person, changes):
    ids = {item["id"] for item in changes}
    if len(ids) != len(changes):
        raise serializers.ValidationError({"relation_changes": "Samme kobling er angitt flere ganger."})
    edges = {edge.pk: edge for edge in OrganizationPerson.objects.select_related("organization")
             .select_for_update().filter(pk__in=ids, tenant_id=person.tenant_id, person=person,
                                        organization__tenant_id=person.tenant_id, sharing_domain__isnull=True)
             .order_by("pk")}
    from .services.organization_archive import archived_ids
    if archived_ids(person.tenant_id).filter(organization_id__in=[edge.organization_id for edge in edges.values()]).exists():
        raise serializers.ValidationError({"relation_changes": "En koblet aktør er arkivert. Last inn på nytt."})
    for item in changes:
        edge = edges.get(item["id"])
        if (not edge or edge.organization_id != item["organization"]
                or edge.title != item["previous_title"] or edge.role != item["previous_role"]):
            raise serializers.ValidationError({"relation_changes": "Koblingen er endret. Last inn på nytt før lagring."})
        if (edge.status == "ACTIVE" and edge.publish_person and edge.organization.is_published
                and not item["confirmed_public"]):
            raise serializers.ValidationError({"relation_changes": "Bekreft endringen på den offentlige aktørsiden."})
        fields = {"title", "role"}.intersection(item)
        for field in fields:
            setattr(edge, field, item[field])
        edge.save(update_fields=fields)


class PersonSerializer(InternalTagsMixin):
    relation_changes = RelationTitleChange(many=True, max_length=100, write_only=True, required=False)
    phone_dial_uri = serializers.SerializerMethodField()
    phone_country_calling_code_hint = serializers.SerializerMethodField()
    phone_region = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=2,
    )
    phone_region_used = serializers.SerializerMethodField()
    contacts = PersonContactSerializer(many=True, read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.all(),
        write_only=True,
        source="tags",
        required=False,
    )
    categories = CategorySerializer(many=True, read_only=True)
    category_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Category.objects.all(),
        write_only=True,
        source="categories",
        required=False,
    )
    subcategories = SubcategorySerializer(many=True, read_only=True)
    subcategory_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Subcategory.objects.select_related("category").all(),
        write_only=True,
        source="subcategories",
        required=False,
    )

    class Meta:
        model = Person
        fields = [
            "id",
            "tenant",
            "full_name",
            "title",
            "relation_changes",
            "email",
            "phone",
            "phone_region",
            "phone_region_used",
            "phone_dial_uri",
            "phone_country_calling_code_hint",
            "website_url",
            "instagram_url",
            "tiktok_url",
            "linkedin_url",
            "facebook_url",
            "youtube_url",
            "tags",
            "tag_ids",
            "internal_tags",
            "internal_tag_names",
            "categories",
            "category_ids",
            "subcategories",
            "subcategory_ids",
            "municipality",
            "note",
            "created_at",
            "updated_at",
            "contacts",
        ]
        read_only_fields = ["tenant"]

    def validate(self, attrs):
        attrs = super().validate(attrs)
        self._phone_identity = None
        phone_region = attrs.pop("phone_region", None)
        phone_supplied = "phone" in attrs
        phone_changed = phone_supplied and (
            self.instance is None or attrs["phone"] != self.instance.phone
        )
        if phone_changed:
            try:
                self._phone_identity = prepare_phone_write(
                    attrs["phone"],
                    region=phone_region,
                )
            except PhoneWriteValidationError as error:
                _phone_error("phone", error)
            attrs["phone"] = self._phone_identity.raw_value
            if (
                self.instance is not None
                and self._phone_identity.normalized_value is not None
                and self.instance.contacts.filter(
                    type="PHONE",
                    normalized_value=self._phone_identity.normalized_value,
                    is_primary=False,
                ).exists()
            ):
                raise serializers.ValidationError(
                    {"phone": "Telefonnummeret finnes allerede på denne personen."}
                )
        tenant_id = self._get_effective_tenant_id()
        tags = attrs.get("tags")
        categories = attrs.get("categories")
        subcategories = attrs.get("subcategories")
        if tenant_id is not None and tags is not None:
            invalid = [tag.name for tag in tags if tag.tenant_id != tenant_id]
            if invalid:
                raise serializers.ValidationError(
                    {"tag_ids": ["All tags must belong to the same tenant as the route."]}
                )

        category_set = set(categories) if categories is not None else set(getattr(self.instance, "categories", []).all() if self.instance else [])
        subcategory_set = set(subcategories) if subcategories is not None else set(getattr(self.instance, "subcategories", []).all() if self.instance else [])

        inferred_categories = {subcategory.category for subcategory in subcategory_set}
        if category_set and inferred_categories and not inferred_categories.issubset(category_set):
            raise serializers.ValidationError(
                {"subcategory_ids": ["Selected underkategorier must belong to the selected hovedkategori."]}
            )

        if categories is not None or subcategories is not None:
            attrs["categories"] = list(category_set | inferred_categories)
        return attrs

    def get_phone_region_used(self, obj):
        for contact in getattr(obj, "contacts", []).all():
            if contact.type == "PHONE" and contact.is_primary:
                return contact.normalization_region
        return None

    def get_phone_dial_uri(self, obj) -> str | None:
        for contact in getattr(obj, "contacts", []).all():
            if contact.type == "PHONE" and contact.is_primary:
                return phone_dial_uri(contact.normalized_value)
        return None

    def get_phone_country_calling_code_hint(self, obj) -> str | None:
        for contact in getattr(obj, "contacts", []).all():
            if contact.type == "PHONE" and contact.is_primary:
                return phone_country_calling_code_hint(
                    normalization_region=contact.normalization_region,
                    default_region=obj.tenant.default_phone_region,
                )
        return None

    def _get_effective_tenant_id(self):
        if self.instance is not None:
            return self.instance.tenant_id
        tenant = self.initial_data.get("tenant") if hasattr(self, "initial_data") else None
        if tenant:
            return int(tenant)
        view = self.context.get("view")
        if view is not None:
            tenant_id = view.kwargs.get("tenant_id")
            if tenant_id is not None:
                return int(tenant_id)
        return None

    def create(self, validated_data):
        if "relation_changes" in validated_data:
            raise serializers.ValidationError({"relation_changes": "Opprett personen før du endrer en kobling."})
        with transaction.atomic():
            person = super().create(validated_data)
            sync_person_fields_to_primary_contacts(
                person,
                fields={field for field in {"email", "phone"} if field in validated_data},
                phone_identity=getattr(self, "_phone_identity", None),
            )
        return person

    def update(self, instance, validated_data):
        changed_contact_fields = {field for field in {"email", "phone"} if field in validated_data}
        with transaction.atomic():
            changes = validated_data.pop("relation_changes", [])
            if "title" in validated_data and instance.person_orgs.exists():
                if validated_data.pop("title") != instance.title:
                    raise serializers.ValidationError({"title": "Endre tittelen hos den enkelte aktøren."})
            if changes:
                update_relation_titles(instance, changes)
            person = super().update(instance, validated_data)
            sync_person_fields_to_primary_contacts(
                person,
                fields=changed_contact_fields,
                phone_identity=getattr(self, "_phone_identity", None),
            )
        return person


class OrganizationPersonSerializer(serializers.ModelSerializer):
    def create(self, validated_data):
        validated_data["title"] = validated_data.get("title") or ""
        return super().create(validated_data)

    def update(self, instance, validated_data):
        # A status change must not save stale title data or move a role
        # to another actor. Edit titles through the scoped person PATCH.
        if any(k in validated_data and validated_data[k] != getattr(instance, k)
               for k in ("person", "organization", "title", "role")):
            raise serializers.ValidationError("Rediger rolle og tittel via personen. Opprett en ny kobling for en annen aktør.")
        updates = {"status", "publish_person"}.intersection(validated_data)
        if updates:
            for field in updates:
                setattr(instance, field, validated_data[field])
            instance.save(update_fields=updates)
        return instance

    def validate(self, attrs):
        attrs = super().validate(attrs)

        tenant_id = self._get_effective_tenant_id(attrs)
        from .services.organization_archive import archived_ids
        organization = attrs.get("organization") or getattr(self.instance, "organization", None)
        if organization and archived_ids(tenant_id).filter(organization_id=organization.pk).exists():
            raise serializers.ValidationError({"organization": "Gjenopprett aktøren i arkivet først."})
        person = attrs.get("person") or getattr(self.instance, "person", None)

        errors = {}
        if tenant_id is not None and organization is not None and organization.tenant_id != tenant_id:
            errors["organization"] = ["Organization must belong to the same tenant as the route."]
        if tenant_id is not None and person is not None and person.tenant_id != tenant_id:
            errors["person"] = ["Person must belong to the same tenant as the route."]
        if organization is not None and person is not None and organization.tenant_id != person.tenant_id:
            errors["person"] = ["Person and organization must belong to the same tenant."]

        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def _get_effective_tenant_id(self, attrs):
        if "tenant" in attrs and attrs["tenant"] is not None:
            return attrs["tenant"].id if hasattr(attrs["tenant"], "id") else attrs["tenant"]
        if self.instance is not None:
            return self.instance.tenant_id
        view = self.context.get("view")
        if view is not None:
            tenant_id = view.kwargs.get("tenant_id")
            if tenant_id is not None:
                return int(tenant_id)
        return None

    class Meta:
        model = OrganizationPerson
        fields = [
            "id",
            "tenant",
            "organization",
            "person",
            "role",
            "title",
            "status",
            "publish_person",
            "created_at",
        ]
        read_only_fields = ["tenant", "created_at"]

class OrganizationPersonNestedSerializer(serializers.ModelSerializer):
    person = PersonForOrganizationSerializer(read_only=True)

    class Meta:
        model = OrganizationPerson
        fields = ["id", "status", "publish_person", "person", "role", "title", "created_at"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Preserve the old nested API shape with the actor-specific value.
        if data.get("person"):
            data["person"]["title"] = instance.legacy_display_title
        return data

class ImportDecisionSerializer(serializers.ModelSerializer):
    decided_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = ImportDecision
        fields = ["id", "import_row", "decided_by", "decision_type", "payload_json", "created_at"]
        read_only_fields = ["import_row", "decided_by", "created_at"]


class ImportDecisionCreateSerializer(serializers.Serializer):
    decision_type = serializers.ChoiceField(choices=ImportDecision.DecisionType.choices)
    payload_json = serializers.JSONField(required=False, default=dict)


class ImportJobDecisionsSerializer(serializers.Serializer):
    row_id = serializers.IntegerField()
    decisions = ImportDecisionCreateSerializer(many=True)


class ImportCommitRequestSerializer(serializers.Serializer):
    skip_unresolved = serializers.BooleanField(required=False, default=False)


class ImportJobGenerateAiSerializer(serializers.Serializer):
    retry_failed = serializers.BooleanField(required=False, default=False)
    batch_size = serializers.IntegerField(required=False, min_value=1, max_value=10, default=1)


class ImportRowSerializer(serializers.ModelSerializer):
    decisions = ImportDecisionSerializer(many=True, read_only=True)

    class Meta:
        model = ImportRow
        fields = [
            "id",
            "import_job",
            "row_number",
            "raw_payload_json",
            "normalized_payload_json",
            "detected_entities_json",
            "match_result_json",
            "ai_suggestions_json",
            "validation_errors_json",
            "warnings_json",
            "row_status",
            "proposed_action",
            "decision_json",
            "created_at",
            "updated_at",
            "decisions",
        ]
        read_only_fields = fields


class ImportJobSerializer(serializers.ModelSerializer):
    tenant = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)
    rows_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = ImportJob
        fields = [
            "id",
            "tenant",
            "created_by",
            "source_type",
            "import_mode",
            "status",
            "filename",
            "file",
            "summary_json",
            "config_json",
            "preview_report_file",
            "error_report_file",
            "committed_at",
            "created_at",
            "updated_at",
            "rows_count",
        ]
        read_only_fields = [
            "tenant",
            "created_by",
            "status",
            "filename",
            "file",
            "summary_json",
            "config_json",
            "preview_report_file",
            "error_report_file",
            "committed_at",
            "created_at",
            "updated_at",
            "rows_count",
        ]


class ImportJobCreateSerializer(serializers.ModelSerializer):
    phone_region = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=2,
    )

    def validate_phone_region(self, value):
        if value in {None, ""}:
            return None
        normalized = value.strip().upper()
        if normalized not in phonenumbers.SUPPORTED_REGIONS:
            raise serializers.ValidationError("Velg en gyldig land-/regionkode.")
        return normalized

    class Meta:
        model = ImportJob
        fields = [
            "id",
            "source_type",
            "import_mode",
            "phone_region",
            "status",
            "tenant",
            "created_by",
            "created_at",
        ]
        read_only_fields = ["id", "status", "tenant", "created_by", "created_at"]


class ImportJobUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = ImportJob
        fields = ["file"]

    def validate_file(self, value):
        if not value:
            raise serializers.ValidationError("File is required.")
        return value


class ExportJobSerializer(serializers.ModelSerializer):
    tenant = serializers.PrimaryKeyRelatedField(read_only=True)
    created_by = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = ExportJob
        fields = [
            "id",
            "tenant",
            "created_by",
            "export_type",
            "format",
            "filters_json",
            "selected_fields_json",
            "status",
            "file",
            "summary_json",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "tenant",
            "created_by",
            "status",
            "file",
            "summary_json",
            "created_at",
            "updated_at",
        ]
