from .permissions import InternalTagPermission
from .services.organization_archive import archived_ids
from django.conf import settings
from django.db import transaction
from django.db.models import Case, Prefetch, When
from django.contrib.auth import authenticate, login, logout
import importlib
from dataclasses import asdict
from django.db.models.deletion import ProtectedError
from django.db.models import Count
from django.db.models import Q
from django.http import FileResponse, HttpResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import mixins, status, viewsets
from rest_framework import serializers as drf_serializers
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema, inline_serializer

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
    ExportJob,
    ImageReviewEvent,
)
from .permissions import (
    ImportExportAccessPermission,
    TenantAccessPermission,
    TenantScopedPermission,
    get_user_global_role,
)
from .serializers import (
    TenantSerializer,
    TenantMembershipSerializer,
    TagSerializer,
    InternalTagSerializer,
    CategorySerializer,
    SubcategorySerializer,
    OrganizationSerializer,
    PersonSerializer,
    OrganizationPersonSerializer,
    PersonContactSerializer,
    ImportJobSerializer,
    ImportJobCreateSerializer,
    ImportJobUploadSerializer,
    ImportRowSerializer,
    ExportJobSerializer,
    ImportJobDecisionsSerializer,
    ImportDecisionSerializer,
    ImportCommitRequestSerializer,
    ImportJobGenerateAiSerializer,
)
from .services.open_graph import refresh_organization_open_graph
from .services.images.candidates import (
    ImageCandidateFeatureDisabledError,
    ImageCandidateFlowError,
    ImageCandidatePermissionDenied,
    approve_image_candidate,
    create_pasted_url_candidate,
    discover_brave_image_candidates,
    discover_official_image_candidates,
    get_brave_search_context,
    get_legacy_image_candidates,
    get_organization_image_state,
    process_image_candidate,
    process_uploaded_image_candidate,
    read_rendition_preview,
    render_candidate_preview,
)
from .services.images.brave import BraveImageSearchError
from .services.images.fetch import SecureImageFetchError
from .services.images.ingest import ImageIngestError
from .services.images.processing import ImageProcessingError
from .services.images.selections import (
    ExpectedRevisionConflictError,
    ImageSelectionError,
    ImageSelectionPermissionDenied,
)
from .services.images.takedown import (
    ImageTakedownError,
    ImageTakedownPermissionDenied,
    formal_takedown_organization_image,
)

import_normalizers_module = importlib.import_module("crm.services.import.normalizers")
import_commit_module = importlib.import_module("crm.services.import.commit")
import_preview_module = importlib.import_module("crm.services.import.preview")
import_reporting_module = importlib.import_module("crm.services.import.reporting")
ImportCommitBlocked = import_commit_module.ImportCommitBlocked
commit_import_job = import_commit_module.commit_import_job
run_import_preview = import_preview_module.run_import_preview
update_job_preview_status = import_preview_module.update_job_preview_status
generate_import_job_ai = import_preview_module.generate_import_job_ai
save_error_report = import_reporting_module.save_error_report
build_import_template_config = import_normalizers_module.build_import_template_config


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfTokenView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"csrfToken": get_token(request)})


def editor_session_user(user):
    from .tenant_access import strict_tenant_access, active_memberships
    memberships = TenantMembership.objects.filter(user=user).select_related("tenant").order_by("tenant__name")
    if strict_tenant_access():
        memberships = active_memberships(user).select_related("tenant").order_by("tenant__name")
    return {
        "id": user.id,
        "username": user.get_username(),
        "display_name": user.get_full_name().strip() or user.get_username(),
        "is_superuser": user.is_superuser,
        "can_access_admin": bool(user.is_active and user.is_staff and not strict_tenant_access()),
        "memberships": TenantMembershipSerializer(memberships, many=True).data,
    }


class SessionView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        if request.user.is_authenticated:
            return Response(
                {
                    "authenticated": True,
                    "user": editor_session_user(request.user),
                }
            )
        return Response({"authenticated": False, "user": None})


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = (request.data.get("username") or "").strip()
        password = request.data.get("password") or ""

        if not username or not password:
            return Response(
                {"non_field_errors": ["Brukernavn og passord er påkrevd."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response(
                {"non_field_errors": ["Ugyldig brukernavn eller passord."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        login(request, user)
        return Response(
            {
                "authenticated": True,
                "user": editor_session_user(user),
            }
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)
        return Response({"authenticated": False, "user": None})


class TenantViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [TenantAccessPermission]
    serializer_class = TenantSerializer

    def get_queryset(self):
        queryset = Tenant.objects.all().order_by("name")
        from .tenant_access import strict_tenant_access, active_memberships
        if strict_tenant_access():
            allowed = queryset.filter(id__in=active_memberships(self.request.user).values("tenant_id"))
            preferred = settings.EDITOR_DEFAULT_OFFICES.get(str(self.request.user.pk))
            if preferred:
                return allowed.order_by(Case(When(slug=preferred, then=0), default=1), "name", "pk")
            return allowed
        if self.request.user.is_superuser:
            return queryset
        memberships = TenantMembership.objects.filter(user=self.request.user).select_related("tenant")
        if not memberships.exists() and get_user_global_role(self.request.user):
            return queryset
        tenants = queryset.filter(id__in=memberships.values("tenant_id"))
        membership_map = {membership.tenant_id: membership for membership in memberships}
        for tenant in tenants:
            tenant._current_user_membership = membership_map.get(tenant.id)
        return tenants


class TagViewSet(viewsets.ModelViewSet):
    permission_classes = [TenantScopedPermission]
    serializer_class = TagSerializer

    def get_queryset(self):
        qs = Tag.objects.all().order_by("name")
        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None:
            qs = qs.filter(tenant_id=tenant_id)
        return qs

    def perform_create(self, serializer):
        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None:
            serializer.save(tenant_id=tenant_id)
        else:
            serializer.save()

    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response({'code':'legacy_tag_protected','detail':'Taggen har bevart proveniens og kan ikke slettes. Du kan fjerne den fra profilen.'},status=409)


class InternalTagViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [InternalTagPermission]
    serializer_class = InternalTagSerializer

    def get_queryset(self):
        return InternalTag.objects.filter(tenant_id=self.kwargs["tenant_id"]).order_by("name", "pk")

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store, max-age=0"
        return response


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]
    queryset = Category.objects.all().order_by("name")
    serializer_class = CategorySerializer


class SubcategoryViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = SubcategorySerializer

    def get_queryset(self):
        qs = Subcategory.objects.select_related("category").all().order_by("category__name", "name")
        category_id = self.request.query_params.get("category")
        if category_id:
            qs = qs.filter(category_id=category_id)
        return qs


class DomainProtectedDestroyMixin:
    def destroy(self, request, *args, **kwargs):
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            return Response(
                {"code": "profile_delete_protected", "detail": "Profilen har beskyttet tilhørighet eller historikk og kan ikke slettes."},
                status=status.HTTP_409_CONFLICT,
            )


class OrganizationViewSet(DomainProtectedDestroyMixin, viewsets.ModelViewSet):
    permission_classes = [TenantScopedPermission]
    serializer_class = OrganizationSerializer

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store, max-age=0"
        response["Pragma"] = "no-cache"
        return response

    @action(detail=False, methods=["post"])
    def brreg(self, request, tenant_id=None):
        from .services.editor_brreg import RegistryError, lookup

        get_object_or_404(Tenant, pk=tenant_id)
        if not request.user.is_active or TenantMembership.objects.filter(
            tenant_id=tenant_id, user=request.user, is_active=False,
        ).exists():
            self.permission_denied(request)
        try:
            return Response({"candidates": lookup(request.data)})
        except RegistryError as exc:
            return Response({"code": exc.code, "detail": str(exc)}, status=exc.status)

    def get_queryset(self):
        public_contacts = PersonContact.objects.filter(is_public=True).order_by(
            "-is_primary", "type", "value"
        )
        active_people = (
            OrganizationPerson.objects.filter(status="ACTIVE")
            .select_related("person")
            .order_by("person__full_name")
            .prefetch_related(Prefetch(
                "person__contacts", queryset=public_contacts, to_attr="_editor_public_contacts"
            ))
        )
        qs = (
            Organization.objects.select_related("tenant").order_by("name")
            .prefetch_related(
                "tags", "categories", "subcategories__category",
                Prefetch("internal_tags", queryset=InternalTag.objects.filter(tenant_id=self.kwargs.get("tenant_id")), to_attr="_editor_internal_tags"),
                Prefetch("org_people", queryset=active_people, to_attr="_editor_active_people"),
            )
        )

        if settings.PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED:
            from .services.images.projection import prefetch_public_image_projection
            qs = prefetch_public_image_projection(qs)

        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None:
            qs = qs.filter(tenant_id=tenant_id).exclude(pk__in=archived_ids(tenant_id))
        return qs

    @action(detail=False, methods=["post"], url_path=r"image-drafts/(?P<draft_action>[a-z-]+)")
    def image_draft(self, request, tenant_id=None, draft_action=None, *, domain_id=None):
        from .services.images import actor_drafts, candidates, safety_guards, storage
        if not isinstance(request.data, dict):
            raise ValidationError("Kontroller bildeutkastet.")
        try:
            value = actor_drafts.command(actor=request.user, tenant_id=int(tenant_id),
                                         action=draft_action, data=request.data, domain_id=domain_id)
        except (safety_guards.ImageSafetyGuardError, storage.ImmutableImageStorageError, OSError):
            return Response({"code": "safety_unavailable", "detail": "Bildet kunne ikke godkjennes."}, status=503)
        except (ImageCandidateFlowError, SecureImageFetchError, BraveImageSearchError,
                ImageSelectionError, ImageProcessingError) as error:
            return self._image_error_response(error)
        if isinstance(value, candidates.CandidatePreview):
            return self._private_image_response(value.body, value.content_type)
        return Response(value)

    def perform_create(self, serializer):
        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None and "image_draft" in self.request.data:
            from .services.images import actor_drafts, storage
            try:
                with transaction.atomic():
                    organization = serializer.save(tenant_id=int(tenant_id))
                    actor_drafts.bind(actor=self.request.user, tenant_id=int(tenant_id), organization=organization,
                                      data=self.request.data["image_draft"])
            except (ImageCandidateFlowError, ImageIngestError, ImageProcessingError, ImageSelectionError,
                    storage.ImmutableImageStorageError, OSError) as error:
                message = ("Bildeutkastet er allerede brukt. Kontroller om aktøren er lagret."
                           if getattr(error, "code", "") == "draft_used" else
                           "Bildevalget kunne ikke bekreftes. Velg bildet på nytt eller fortsett uten bilde.")
                raise ValidationError({"image_draft": [message]}) from None
            return
        if tenant_id is not None:
            serializer.save(tenant_id=tenant_id)
        else:
            serializer.save()

    def perform_update(self, serializer):
        serializer.save()
        # Prefetch to_attr is not invalidated by DRF after a publication edit.
        if hasattr(serializer.instance, "_editor_internal_tags"):
            del serializer.instance._editor_internal_tags
        if hasattr(serializer.instance, "_public_image_projection_selections"):
            del serializer.instance._public_image_projection_selections


    @action(detail=True, methods=["post"], url_path="refresh-preview")
    def refresh_preview(self, request, tenant_id=None, pk=None):
        organization = self.get_object()
        refresh_organization_open_graph(organization, force=True)
        organization.refresh_from_db()
        serializer = self.get_serializer(organization)
        return Response(serializer.data)

    def _image_error_response(self, error):
        from .services.images.publication import ImagePublicationError
        from .services.images.releases import ImageReleaseError, ImageReleaseChecksumDenied, InvalidImageReleaseError
        from .services.images.bridge_client import ImageSafetyBridgeError
        from .services.images.materialization import ImageMaterializationError
        code = getattr(error, "code", "image_flow_error")
        if isinstance(error, ImagePublicationError):
            response_status = error.status_code
        elif isinstance(error, BraveImageSearchError) and code == "brave_not_authorized":
            response_status = status.HTTP_403_FORBIDDEN
        elif isinstance(error, ImageReleaseChecksumDenied):
            return Response({"code": "image_denied", "detail": "Bildet er sperret av sikkerhets- eller rettighetsgrunner. Velg et annet bilde."}, status=409)
        elif isinstance(error, InvalidImageReleaseError):
            return Response({"code": "image_not_ready", "detail": "Dette bildet kan ikke tas i bruk på PUBLIC. Kontroller gjeldende bildevalg og godkjenning."}, status=409)
        elif isinstance(error, (ImageReleaseError, ImageSafetyBridgeError, ImageMaterializationError)):
            response_status = status.HTTP_503_SERVICE_UNAVAILABLE
            code = "public_release_unavailable"
        elif isinstance(
            error,
            (
                ImageCandidatePermissionDenied,
                ImageSelectionPermissionDenied,
                ImageTakedownPermissionDenied,
            ),
        ):
            response_status = status.HTTP_403_FORBIDDEN
        elif code == "not_found":
            response_status = status.HTTP_404_NOT_FOUND
        elif isinstance(error, ExpectedRevisionConflictError):
            response_status = status.HTTP_409_CONFLICT
            code = "revision_conflict"
        elif code == "takedown_conflict":
            response_status = status.HTTP_409_CONFLICT
        elif isinstance(error, ImageCandidateFeatureDisabledError):
            response_status = status.HTTP_404_NOT_FOUND
        elif code == "safety_unavailable":
            response_status = status.HTTP_503_SERVICE_UNAVAILABLE
        elif isinstance(error, BraveImageSearchError) and code in {
            "brave_not_configured",
            "provider_timeout",
            "provider_unavailable",
            "provider_rate_limited",
        }:
            response_status = status.HTTP_503_SERVICE_UNAVAILABLE
        elif isinstance(error, BraveImageSearchError) and code == "provider_malformed":
            response_status = status.HTTP_502_BAD_GATEWAY
        else:
            response_status = status.HTTP_400_BAD_REQUEST
        return Response(
            {"code": code, "detail": (
                "Offentlig bilde kunne ikke bekreftes. Kontroller status og prøv samme bilde igjen."
                if code == "public_release_unavailable" else str(error)
            )},
            status=response_status,
        )

    @staticmethod
    def _private_image_response(body: bytes, content_type: str) -> HttpResponse:
        response = HttpResponse(body, content_type=content_type)
        response["Cache-Control"] = "private, no-store, max-age=0"
        response["Pragma"] = "no-cache"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @action(detail=True, methods=["post"], url_path="images/discover")
    def discover_images(self, request, tenant_id=None, pk=None):
        try:
            candidates = discover_official_image_candidates(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
            )
            return Response({"candidates": [asdict(candidate) for candidate in candidates]})
        except (ImageCandidateFlowError, SecureImageFetchError) as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["get"], url_path="images/legacy-candidates")
    def legacy_image_candidates(self, request, tenant_id=None, pk=None):
        try:
            candidates = get_legacy_image_candidates(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
            )
            return Response({"candidates": [asdict(candidate) for candidate in candidates]})
        except ImageCandidateFlowError as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["get"], url_path="images/search-context")
    def image_search_context(self, request, tenant_id=None, pk=None):
        try:
            return Response(
                get_brave_search_context(
                    actor=request.user,
                    tenant_id=int(tenant_id),
                    organization_id=int(pk),
                )
            )
        except (ImageCandidateFlowError, BraveImageSearchError) as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["post"], url_path="images/brave-search")
    def brave_image_search(self, request, tenant_id=None, pk=None):
        try:
            search_query, query_sources, candidates = discover_brave_image_candidates(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
                query=request.data.get("query"),
                municipality=request.data.get("municipality"),
                category_id=request.data.get("category_id"),
                person_id=request.data.get("person_id"),
                query_edited=request.data.get("query_edited", False),
            )
            return Response(
                {
                    "search_query": search_query,
                    "query_sources": list(query_sources),
                    "candidates": [asdict(candidate) for candidate in candidates],
                }
            )
        except (ImageCandidateFlowError, BraveImageSearchError) as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["post"], url_path="images/url-candidate")
    def pasted_url_image_candidate(self, request, tenant_id=None, pk=None):
        try:
            candidate = create_pasted_url_candidate(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
                image_url=request.data.get("image_url"),
            )
            return Response({"candidate": asdict(candidate)})
        except (ImageCandidateFlowError, SecureImageFetchError) as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["post"], url_path="images/candidate-preview")
    def candidate_image_preview(self, request, tenant_id=None, pk=None):
        try:
            preview = render_candidate_preview(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
                candidate_ref=request.data.get("candidate_ref"),
                original=request.data.get("original", False),
            )
            response = self._private_image_response(preview.body, preview.content_type)
            response["X-Image-Width"] = str(preview.width)
            response["X-Image-Height"] = str(preview.height)
            return response
        except (ImageCandidateFlowError, SecureImageFetchError) as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["post"], url_path="images/process")
    def process_candidate_image(self, request, tenant_id=None, pk=None):
        try:
            result = process_image_candidate(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
                candidate_ref=request.data.get("candidate_ref"),
                image_kind=request.data.get("image_kind"),
                focus_x=request.data.get("focus_x"),
                focus_y=request.data.get("focus_y"),
                zoom=request.data.get("zoom"),
            )
            return Response(
                {
                    "approval_ref": result.approval_ref,
                    "rendition_preview_ref": result.rendition_preview_ref,
                    "asset_id": result.asset_id,
                    "rendition_set_id": result.rendition_set_id,
                    "variants": result.variants,
                    "warnings": result.warnings,
                    "status": result.status,
                }
            )
        except (
            ImageCandidateFlowError,
            SecureImageFetchError,
            ImageIngestError,
            ImageProcessingError,
        ) as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["post"], url_path="images/upload-process")
    def process_uploaded_candidate_image(self, request, tenant_id=None, pk=None):
        try:
            result = process_uploaded_image_candidate(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
                upload=request.data.get("file"),
                image_kind=request.data.get("image_kind"),
                focus_x=request.data.get("focus_x"),
                focus_y=request.data.get("focus_y"),
                zoom=request.data.get("zoom"),
            )
            return Response(
                {
                    "approval_ref": result.approval_ref,
                    "rendition_preview_ref": result.rendition_preview_ref,
                    "asset_id": result.asset_id,
                    "rendition_set_id": result.rendition_set_id,
                    "variants": result.variants,
                    "warnings": result.warnings,
                    "status": result.status,
                }
            )
        except (
            ImageCandidateFlowError,
            ImageIngestError,
            ImageProcessingError,
        ) as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["post"], url_path="images/rendition-preview")
    def rendition_image_preview(self, request, tenant_id=None, pk=None):
        try:
            body, content_type = read_rendition_preview(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
                preview_ref=request.data.get("preview_ref"),
                variant=request.data.get("variant"),
            )
            return self._private_image_response(body, content_type)
        except ImageCandidateFlowError as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["post"], url_path="images/approve")
    def approve_candidate_image(self, request, tenant_id=None, pk=None):
        if not isinstance(request.data, dict) or request.data.get("rights_confirmed") is not True:
            return Response({"code": "rights_confirmation_required", "detail": "Bekreft rettigheter og eventuell kreditering før godkjenning."}, status=400)
        try:
            result = approve_image_candidate(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
                approval_ref=request.data.get("approval_ref"),
                expected_revision=request.data.get("expected_revision"),
                alt_text=request.data.get("alt_text", ""),
                public_credit=request.data.get("public_credit") or "",
            )
            return Response(
                {
                    "selection_id": result.selection.pk,
                    "revision": result.selection.revision,
                    "status": result.selection.status,
                    "event_id": result.event.pk,
                }
            )
        except (ImageCandidateFlowError, ImageSelectionError) as error:
            return self._image_error_response(error)

    @action(detail=True, methods=["get"], url_path="images/state")
    def organization_image_state(self, request, tenant_id=None, pk=None):
        try:
            return Response(
                get_organization_image_state(
                    actor=request.user,
                    tenant_id=int(tenant_id),
                    organization_id=int(pk),
                )
            )
        except ImageCandidateFlowError as error:
            return self._image_error_response(error)

    def _public_image_command(self, request, tenant_id, pk, command):
        from .services.images.publication import ImagePublicationError
        from .services.images.releases import ImageReleaseError
        from .services.images.bridge_client import ImageSafetyBridgeError
        from .services.images.materialization import ImageMaterializationError
        from django.db import OperationalError
        if not isinstance(request.data, dict) or set(request.data) != {"expected_revision", "confirmed"}:
            return Response({"code": "invalid_publication", "detail": "Oppgi bare gjeldende revisjon og eksplisitt bekreftelse."}, status=400)
        self.get_object()
        try:
            return Response(command(actor=request.user, tenant_id=int(tenant_id), organization_id=int(pk),
                expected_revision=request.data['expected_revision'], confirmed=request.data['confirmed']))
        except (ImagePublicationError, ImageReleaseError, ImageSelectionError,
                ImageSafetyBridgeError, ImageMaterializationError) as error:
            return self._image_error_response(error)
        except OperationalError:
            return Response({"code": "publication_unverified", "detail": "Handlingen kunne ikke bekreftes. Kontroller status før du prøver igjen."}, status=503)

    @action(detail=True, methods=["post"], url_path="images/publish")
    def publish_image(self, request, tenant_id=None, pk=None):
        from .services.images.publication import publish_organization_image
        return self._public_image_command(request, tenant_id, pk, publish_organization_image)

    @action(detail=True, methods=["post"], url_path="images/complete")
    def complete_image(self, request, tenant_id=None, pk=None):
        from .services.images.publication import complete_organization_image
        return self._public_image_command(request, tenant_id, pk, complete_organization_image)

    @action(detail=True, methods=["get"], url_path=r"images/active-preview/(?P<revision>[0-9]+)/(?P<variant>square|landscape|share)")
    def active_image_preview(self, request, tenant_id=None, pk=None, revision=None, variant=None):
        """Authenticated current image, including an unpublished actor.

        Never accepts a caller-selected release, storage key or publication bypass.
        The public media route always retains its default publication requirement.
        """
        from django.contrib.auth import get_user_model
        from .models import OrganizationImageRelease, OrganizationImageSelection
        from .services.images.candidates import _validate_actor
        from .services.images.serving import prepare_public_image, PublicImageNotFound, PublicImageUnavailable
        from .services.images.publication import publication_enabled
        if not publication_enabled():
            return Response(status=404)
        revision = int(revision)
        if not 0 < revision <= 9223372036854775807:
            return Response(status=404)
        actor = get_user_model().objects.filter(pk=request.user.pk, is_active=True).first()
        if actor is None:
            return Response(status=403)
        if not actor.is_superuser and not TenantMembership.objects.filter(
            user_id=actor.pk, tenant_id=int(tenant_id), is_active=True,
        ).exists():
            return Response(status=403)
        try:
            _validate_actor(actor, int(tenant_id), allow_reader=True)
            organization = self.get_object()
            selection = OrganizationImageSelection.objects.filter(
                tenant_id=int(tenant_id), organization_id=organization.pk,
                revision=revision, status=OrganizationImageSelection.Status.ACTIVE,
                selection_kind=OrganizationImageSelection.SelectionKind.ASSET,
            ).first()
            if selection is None:
                return Response(status=404)
            release = OrganizationImageRelease.objects.filter(selection_id=selection.pk).first()
            if release is None:
                return Response(status=404)
            mapping = release.renditions.filter(variant=variant).first()
            if mapping is None:
                return Response(status=404)
            from image_safety.release_keys import PUBLIC_RELEASE_EXTENSIONS
            prepared = prepare_public_image(release_id=str(release.release_id), variant=variant,
                extension=PUBLIC_RELEASE_EXTENSIONS[mapping.output_format], require_published=False)
        except ImageCandidateFlowError as error:
            return self._image_error_response(error)
        except PublicImageNotFound:
            return Response(status=404)
        except PublicImageUnavailable:
            return Response(status=503)
        response = HttpResponse(status=200, content_type=prepared.content_type)
        response["Content-Length"] = str(prepared.content_length)
        response["X-Accel-Redirect"] = prepared.internal_redirect
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @action(detail=True, methods=["post"], url_path="images/fallback")
    def image_fallback(self, request, tenant_id=None, pk=None):
        from .services.images.publication import use_organization_image_fallback
        return self._public_image_command(request, tenant_id, pk, use_organization_image_fallback)

    @extend_schema(
        request=inline_serializer(
            name="FormalImageTakedownRequest",
            fields={
                "reason_code": drf_serializers.ChoiceField(
                    choices=ImageReviewEvent.TakedownReason.choices
                )
            },
        ),
        responses={
            200: inline_serializer(
                name="FormalImageTakedownResponse",
                fields={
                    "selection_id": drf_serializers.IntegerField(),
                    "revision": drf_serializers.IntegerField(),
                    "review_event_id": drf_serializers.IntegerField(),
                    "idempotent_retry": drf_serializers.BooleanField(),
                    "release_disposition": drf_serializers.CharField(),
                    "checksum_disposition": drf_serializers.CharField(),
                    "anchor_cursor": drf_serializers.IntegerField(),
                    "origin_files_deleted": drf_serializers.IntegerField(),
                    "origin_files_already_missing": drf_serializers.IntegerField(),
                },
            )
        },
    )
    @action(detail=True, methods=["post"], url_path="images/takedown")
    def formal_image_takedown(self, request, tenant_id=None, pk=None):
        if not isinstance(request.data, dict) or set(request.data) != {"reason_code"}:
            return Response(
                {
                    "code": "invalid_takedown",
                    "detail": "The takedown request accepts reason_code only.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            result = formal_takedown_organization_image(
                actor=request.user,
                tenant_id=int(tenant_id),
                organization_id=int(pk),
                reason_code=request.data.get("reason_code"),
            )
        except ImageTakedownError as error:
            return self._image_error_response(error)
        return Response(
            {
                "selection_id": result.selection_id,
                "revision": result.selection_revision,
                "review_event_id": result.review_event_id,
                "idempotent_retry": result.idempotent_retry,
                "release_disposition": result.release_disposition,
                "checksum_disposition": result.checksum_disposition,
                "anchor_cursor": result.anchor_cursor,
                "origin_files_deleted": result.origin_files_deleted,
                "origin_files_already_missing": result.origin_files_already_missing,
            }
        )


class PersonViewSet(DomainProtectedDestroyMixin, viewsets.ModelViewSet):
    permission_classes = [TenantScopedPermission]
    serializer_class = PersonSerializer

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store, max-age=0"
        response["Pragma"] = "no-cache"
        return response

    def get_queryset(self):
        qs = Person.objects.select_related("tenant").order_by("full_name").prefetch_related("contacts", "tags", "subcategories__category", Prefetch("internal_tags", queryset=InternalTag.objects.filter(tenant_id=self.kwargs.get("tenant_id")), to_attr="_editor_internal_tags"))
        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None:
            qs = qs.filter(tenant_id=tenant_id)
        return qs

    def perform_create(self, serializer):
        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None:
            serializer.save(tenant_id=tenant_id)
        else:
            serializer.save()


class OrganizationPersonViewSet(viewsets.ModelViewSet):
    permission_classes = [TenantScopedPermission]
    serializer_class = OrganizationPersonSerializer

    def get_queryset(self):
        qs = OrganizationPerson.objects.exclude(organization_id__in=archived_ids(self.kwargs.get("tenant_id"))).order_by("-created_at")
        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None:
            qs = qs.filter(tenant_id=tenant_id)
        return qs

    def perform_create(self, serializer):
        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None:
            serializer.save(tenant_id=tenant_id)
        else:
            serializer.save()


class PersonContactViewSet(viewsets.ModelViewSet):
    permission_classes = [TenantScopedPermission]
    serializer_class = PersonContactSerializer

    def get_queryset(self):
        qs = PersonContact.objects.select_related("tenant").order_by("-is_primary", "type", "value")
        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None:
            qs = qs.filter(tenant_id=tenant_id)

        person_id = self.request.query_params.get("person")
        if person_id:
            qs = qs.filter(person_id=person_id)
        return qs

    def perform_create(self, serializer):
        tenant_id = self.kwargs.get("tenant_id")
        if tenant_id is not None:
            serializer.save(tenant_id=tenant_id)
        else:
            serializer.save()


class ImportRowPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 200


class TenantScopedImportExportViewSet(viewsets.GenericViewSet):
    permission_classes = [ImportExportAccessPermission]

    def get_tenant(self):
        return get_object_or_404(Tenant, pk=self.kwargs["tenant_id"])


class ImportJobViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    TenantScopedImportExportViewSet,
):
    pagination_class = None

    def get_queryset(self):
        return (
            ImportJob.objects.filter(tenant_id=self.kwargs["tenant_id"], workflow_version=1)
            .select_related("tenant", "created_by")
            .annotate(rows_count=Count("rows"))
            .order_by("-created_at")
        )

    def get_serializer_class(self):
        if self.action == "create":
            return ImportJobCreateSerializer
        if self.action == "upload":
            return ImportJobUploadSerializer
        if self.action == "rows":
            return ImportRowSerializer
        if self.action == "generate_ai":
            return ImportJobGenerateAiSerializer
        return ImportJobSerializer

    def perform_create(self, serializer):
        tenant = self.get_tenant()
        phone_region_supplied = "phone_region" in serializer.validated_data
        requested_phone_region = serializer.validated_data.pop("phone_region", None)
        resolved_phone_region = (
            requested_phone_region
            if phone_region_supplied
            else tenant.default_phone_region
        )
        serializer.save(
            tenant=tenant,
            created_by=self.request.user,
            config_json=build_import_template_config(
                serializer.validated_data["import_mode"],
                phone_region=resolved_phone_region,
            ),
        )

    @action(detail=True, methods=["post"], url_path="upload")
    def upload(self, request, tenant_id=None, pk=None):
        job = self.get_object()
        serializer = self.get_serializer(job, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        uploaded_file = serializer.validated_data["file"]
        job.file = uploaded_file
        job.filename = uploaded_file.name
        job.status = ImportJob.Status.UPLOADED
        job.save(update_fields=["file", "filename", "status", "updated_at"])

        response_serializer = ImportJobSerializer(job, context=self.get_serializer_context())
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="rows")
    def rows(self, request, tenant_id=None, pk=None):
        job = self.get_object()
        queryset = job.rows.all().prefetch_related("decisions")
        status_filter = request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(row_status=status_filter)
        action_filter = request.query_params.get("action")
        if action_filter:
            queryset = queryset.filter(proposed_action=action_filter)
        search = request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(raw_payload_json__icontains=search)
                | Q(normalized_payload_json__icontains=search)
                | Q(validation_errors_json__icontains=search)
                | Q(warnings_json__icontains=search)
            )
        paginator = ImportRowPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = ImportRowSerializer(page if page is not None else queryset, many=True)
        if page is not None:
            return paginator.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="preview")
    def preview(self, request, tenant_id=None, pk=None):
        job = self.get_object()
        try:
            run_import_preview(job)
        except ValueError as exc:
            raise ValidationError({"detail": str(exc)})
        serializer = ImportJobSerializer(job, context=self.get_serializer_context())
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="generate-ai")
    def generate_ai(self, request, tenant_id=None, pk=None):
        job = self.get_object()
        serializer = self.get_serializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        generate_import_job_ai(
            job,
            retry_failed=serializer.validated_data["retry_failed"],
            batch_size=serializer.validated_data["batch_size"],
        )
        response_serializer = ImportJobSerializer(job, context=self.get_serializer_context())
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="decisions")
    def decisions(self, request, tenant_id=None, pk=None):
        job = self.get_object()
        payload = request.data if isinstance(request.data, list) else request.data.get("rows", [])
        serializer = ImportJobDecisionsSerializer(data=payload, many=True)
        serializer.is_valid(raise_exception=True)

        rows_by_id = {row.id: row for row in job.rows.all()}
        results = []
        for row_payload in serializer.validated_data:
            row = rows_by_id.get(row_payload["row_id"])
            if row is None:
                raise ValidationError({"row_id": f"Row {row_payload['row_id']} does not belong to this import job."})
            row.decisions.all().delete()
            created = []
            skip_row = False
            for decision_payload in row_payload["decisions"]:
                decision = row.decisions.create(
                    decided_by=request.user,
                    decision_type=decision_payload["decision_type"],
                    payload_json=decision_payload.get("payload_json") or {},
                )
                created.append(decision)
                if decision.decision_type == decision.DecisionType.SKIP_ROW:
                    skip_row = True
            row.decision_json = {"decisions": [decision.payload_json | {"decision_type": decision.decision_type} for decision in created]}
            if skip_row:
                row.row_status = row.RowStatus.SKIPPED
                row.proposed_action = row.ProposedAction.SKIP
            else:
                row.row_status = row.RowStatus.VALID
            row.save(update_fields=["decision_json", "row_status", "proposed_action", "updated_at"])
            results.append({"row_id": row.id, "decisions": ImportDecisionSerializer(created, many=True).data})

        update_job_preview_status(job)
        return Response({"results": results}, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], url_path="commit")
    def commit(self, request, tenant_id=None, pk=None):
        job = self.get_object()
        serializer = ImportCommitRequestSerializer(data=request.data or {})
        serializer.is_valid(raise_exception=True)
        try:
            commit_import_job(job, skip_unresolved=serializer.validated_data["skip_unresolved"])
        except ImportCommitBlocked as exc:
            raise ValidationError({"detail": str(exc)})
        response_serializer = ImportJobSerializer(job, context=self.get_serializer_context())
        return Response(response_serializer.data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["get"], url_path="error-report")
    def error_report(self, request, tenant_id=None, pk=None):
        job = self.get_object()
        save_error_report(job)
        file_handle = job.error_report_file.open("rb")
        return FileResponse(file_handle, as_attachment=True, filename=job.error_report_file.name.rsplit("/", 1)[-1])


class ExportJobViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    TenantScopedImportExportViewSet,
):
    pagination_class = None
    serializer_class = ExportJobSerializer

    def get_queryset(self):
        return (
            ExportJob.objects.filter(tenant_id=self.kwargs["tenant_id"])
            .select_related("tenant", "created_by")
            .order_by("-created_at")
        )

    def perform_create(self, serializer):
        serializer.save(tenant=self.get_tenant(), created_by=self.request.user)
