from django.contrib import admin
from django.forms.models import BaseInlineFormSet
from django.core.exceptions import ValidationError

from .models import (
    Tenant,
    TenantMembership,
    Tag,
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


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    exclude = ("sharing_domain",)
    list_display = ("id", "name", "slug", "created_at")
    search_fields = ("name", "slug")


@admin.register(TenantMembership)
class TenantMembershipAdmin(admin.ModelAdmin):
    exclude = ("is_active",)  # Inactive ADR-011 foundation; no new Admin control.
    list_display = ("id", "tenant", "user", "role", "created_at")
    list_filter = ("tenant", "role")
    search_fields = ("tenant__name", "user__username", "user__email")

    # Membership mutations use the scoped, audited service, including for superusers.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class PersonContactInlineFormSet(BaseInlineFormSet):
    def save_new(self, form, commit=True):
        instance = super().save_new(form, commit=False)

        # self.instance er Person-objektet i admin
        instance.person = self.instance
        instance.tenant = self.instance.tenant

        if commit:
            instance.save()
            form.save_m2m()

        return instance



class PersonContactInline(admin.TabularInline):
    model = PersonContact
    formset = PersonContactInlineFormSet
    extra = 0
    fields = ("type", "value", "is_primary", "is_public")

class PersonContactInlineFormSet(BaseInlineFormSet):
    def save_new(self, form, commit=True):
        instance = super().save_new(form, commit=False)

        # self.instance er Person-objektet i admin
        instance.person = self.instance
        instance.tenant = self.instance.tenant

        if commit:
            instance.save()
            form.save_m2m()

        return instance


class OrganizationPersonInlineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        for form in self.initial_forms:
            if "person" in form.changed_data and not self._should_delete_form(form):
                raise ValidationError("Opprett en ny kobling for en annen person. Rolle og tittel følger koblingen.")

    def save_new(self, form, commit=True):
        instance = super().save_new(form, commit=False)

        # self.instance er Organization-objektet i admin
        instance.organization = self.instance
        instance.title = ""
        instance.tenant = self.instance.tenant

        if commit:
            instance.save()
            form.save_m2m()

        return instance


class OrganizationPersonInline(admin.TabularInline):
    exclude = ("sharing_domain", "role", "title")
    model = OrganizationPerson
    formset = OrganizationPersonInlineFormSet
    extra = 0
    autocomplete_fields = ("person",)
    fields = ("person", "status", "publish_person")


class BoundLegacyTenantAdminMixin:
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if obj is not None and obj.sharing_domain_id is not None and "tenant" in form.base_fields:
            # Django validates the disabled field from the existing instance,
            # including forged POSTs. The database guard covers non-form writes.
            form.base_fields["tenant"].disabled = True
        return form


@admin.register(Organization)
class OrganizationAdmin(BoundLegacyTenantAdminMixin, admin.ModelAdmin):
    def get_queryset(self, request):
        from .services.organization_archive import current_archives
        return super().get_queryset(request).exclude(pk__in=current_archives().values("organization_id"))

    exclude = ("sharing_domain", "canonical_write_stamp", "internal_tags")
    list_display = ("id", "name", "tenant", "org_number", "email", "is_published", "created_at")
    list_filter = ("tenant", "is_published")
    search_fields = ("name", "org_number", "email")
    inlines = [OrganizationPersonInline]
    filter_horizontal = ("tags", "subcategories")


@admin.register(Person)
class PersonAdmin(BoundLegacyTenantAdminMixin, admin.ModelAdmin):
    readonly_fields = ("title",)
    exclude = ("sharing_domain", "canonical_write_stamp", "internal_tags")
    list_display = ("id", "full_name", "tenant", "email", "phone", "municipality", "created_at")
    list_filter = ("tenant",)
    search_fields = ("full_name", "email", "phone")
    inlines = [PersonContactInline]
    filter_horizontal = ("tags", "subcategories")


@admin.register(OrganizationPerson)
class OrganizationPersonAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return ("tenant", "person", "organization") if obj else ()

    def save_model(self, request, obj, form, change):
        if not change:
            obj.title = ""
        super().save_model(request, obj, form, change)

    exclude = ("sharing_domain", "role", "title")
    list_display = ("id", "tenant", "organization", "person", "status", "publish_person", "created_at")
    list_filter = ("tenant", "status", "publish_person")
    search_fields = ("organization__name", "person__full_name", "person__email")


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "tenant", "created_at")
    list_filter = ("tenant",)
    search_fields = ("name", "slug")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "created_at")
    search_fields = ("name", "slug")


@admin.register(Subcategory)
class SubcategoryAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "category", "created_at")
    list_filter = ("category",)
    search_fields = ("name", "slug", "category__name")


class LegacyImportAdminMixin:
    import_scope = "workflow_version"
    def get_queryset(self, request):
        return super().get_queryset(request).filter(**{self.import_scope: 1})
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "import_job":
            kwargs["queryset"] = ImportJob.objects.filter(workflow_version=1)
        elif db_field.name == "import_row":
            kwargs["queryset"] = ImportRow.objects.filter(import_job__workflow_version=1)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(ImportJob)
class ImportJobAdmin(LegacyImportAdminMixin, admin.ModelAdmin):
    list_display = ("id", "tenant", "source_type", "import_mode", "status", "filename", "created_by", "created_at")
    list_filter = ("tenant", "source_type", "import_mode", "status")
    search_fields = ("filename", "created_by__username")


@admin.register(ImportRow)
class ImportRowAdmin(LegacyImportAdminMixin, admin.ModelAdmin):
    import_scope = "import_job__workflow_version"
    list_display = ("id", "import_job", "row_number", "row_status", "proposed_action", "created_at")
    list_filter = ("row_status", "proposed_action", "import_job__tenant")
    search_fields = ("import_job__id",)


@admin.register(ImportDecision)
class ImportDecisionAdmin(LegacyImportAdminMixin, admin.ModelAdmin):
    import_scope = "import_row__import_job__workflow_version"
    list_display = ("id", "import_row", "decision_type", "decided_by", "created_at")
    list_filter = ("decision_type", "import_row__import_job__tenant")
    search_fields = ("decided_by__username", "import_row__import_job__id")


@admin.register(ImportCommitLog)
class ImportCommitLogAdmin(LegacyImportAdminMixin, admin.ModelAdmin):
    import_scope = "import_job__workflow_version"
    list_display = ("id", "import_job", "import_row", "entity_type", "entity_id", "action", "created_at")
    list_filter = ("entity_type", "action", "import_job__tenant")
    search_fields = ("import_job__id", "entity_id")


@admin.register(ExportJob)
class ExportJobAdmin(admin.ModelAdmin):
    list_display = ("id", "tenant", "export_type", "format", "status", "created_by", "created_at")
    list_filter = ("tenant", "export_type", "format", "status")
    search_fields = ("created_by__username",)
