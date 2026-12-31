from .archive_views import ActorArchiveView
from .import_history_views import HistoryView, HistoryReportView, ManagedExportView
from .import_completion_views import FinalView, ResultView, ReportView
from .managed_profile_views import ManagedActorCreateView, ManagedActorRegistryView
from .managed_image_views import ManagedOrganizationImageView,ManagedImageReadBackView,ManagedActorImageDraftView
from .canonical_assignment_views import CanonicalMatchView, CanonicalCreateView, CanonicalAddView, AssignmentReadBackView, ImageHomeView, ImageHomeReadBackView
from .managed_profile_views import ManagedProfileView, ManagedProfileListView, ManagedProfileReadBackView
from .sharing_tag_views import EditorialTagContextView, ProfileEditorialTagsView, ProfileTagReadBackView
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .access_management_views import (ManagementContextView, MembershipManagementView,
    AgreementPublicationView, OwnAcceptanceView, OwnRevocationView)
from .views import (
    CsrfTokenView,
    SessionView,
    LoginView,
    LogoutView,
    TenantViewSet,
    TagViewSet,
    InternalTagViewSet,
    CategoryViewSet,
    SubcategoryViewSet,
    OrganizationViewSet,
    PersonViewSet,
    OrganizationPersonViewSet,
    PersonContactViewSet,
    ImportJobViewSet,
    ExportJobViewSet,
)

from crm.contact_views import ContactProfileView, ContactReadBackView, ContactPreviewView, ContactCreateView, ContactCreatedReadBackView, ContactNewPreviewView, ActorContactsView

router = DefaultRouter()
router.register(r"tenants", TenantViewSet, basename="tenant")
router.register(r"categories", CategoryViewSet, basename="category")
router.register(r"subcategories", SubcategoryViewSet, basename="subcategory")

tenant_router = DefaultRouter()
tenant_router.register(r"tags", TagViewSet, basename="tenant-tags")
tenant_router.register(r"internal-tags", InternalTagViewSet, basename="tenant-internal-tags")
tenant_router.register(r"organizations", OrganizationViewSet, basename="tenant-organizations")
tenant_router.register(r"persons", PersonViewSet, basename="tenant-persons")
tenant_router.register(r"organization-people", OrganizationPersonViewSet, basename="tenant-organization-people")
tenant_router.register(r"person-contacts", PersonContactViewSet, basename="tenant-person-contacts")
tenant_router.register(r"import-jobs", ImportJobViewSet, basename="tenant-import-jobs")
tenant_router.register(r"export-jobs", ExportJobViewSet, basename="tenant-export-jobs")

urlpatterns = [
    path("tenants/<int:tenant_id>/actor-archive/", ActorArchiveView.as_view()),
    path("tenants/<int:tenant_id>/actor-archive/<int:actor_id>/", ActorArchiveView.as_view()),
    path("tenants/<int:tenant_id>/contact-persons/new/", ContactCreateView.as_view(), {"organization_id": None}),
    path("tenants/<int:tenant_id>/contact-persons/at/<int:organization_id>/", ContactCreateView.as_view()),
    path("tenants/<int:tenant_id>/contact-persons/at/<int:organization_id>/preview/", ContactNewPreviewView.as_view()),
    path("tenants/<int:tenant_id>/contact-actors/<int:organization_id>/", ActorContactsView.as_view()),
    path("tenants/<int:tenant_id>/contact-persons/read-back/", ContactCreatedReadBackView.as_view()),
    path("tenants/<int:tenant_id>/contact-profiles/<int:person_id>/", ContactProfileView.as_view()),
    path("tenants/<int:tenant_id>/contact-profiles/<int:person_id>/preview/", ContactPreviewView.as_view()),
    path("tenants/<int:tenant_id>/contact-profiles/<int:person_id>/read-back/", ContactReadBackView.as_view()),
    path("tenants/<int:tenant_id>/canonical-match/<str:entity_type>/", CanonicalMatchView.as_view()),
    path("tenants/<int:tenant_id>/canonical-create/", CanonicalCreateView.as_view()),
    path("tenants/<int:tenant_id>/canonical-assign/<str:entity_type>/<int:entity_id>/", CanonicalAddView.as_view()),
    path("tenants/<int:tenant_id>/canonical-assignment-read-back/", AssignmentReadBackView.as_view()),
    path("tenants/<int:tenant_id>/managed-image-drafts/<str:action>/", ManagedActorImageDraftView.as_view()),
    path("tenants/<int:tenant_id>/managed-images/<int:entity_id>/read-back/", ManagedImageReadBackView.as_view()),
    path("tenants/<int:tenant_id>/managed-images/<int:entity_id>/active-preview/<int:revision>/<str:variant>/", ManagedOrganizationImageView.as_view(), {"action":"active-preview"},name="managed-organization-image-active-preview"),
    path("tenants/<int:tenant_id>/managed-images/<int:entity_id>/<str:action>/", ManagedOrganizationImageView.as_view()),
    path("tenants/<int:tenant_id>/image-home/<int:entity_id>/", ImageHomeView.as_view()),
    path("tenants/<int:tenant_id>/image-home/<int:entity_id>/read-back/", ImageHomeReadBackView.as_view()),
    path("tenants/<int:tenant_id>/managed-profiles/organization/new/", ManagedActorCreateView.as_view()),
    path("tenants/<int:tenant_id>/managed-profiles/organization/brreg/", ManagedActorRegistryView.as_view()),
    path("tenants/<int:tenant_id>/managed-profiles/<str:entity_type>/", ManagedProfileListView.as_view()),
    path("tenants/<int:tenant_id>/managed-profiles/<str:entity_type>/<int:entity_id>/", ManagedProfileView.as_view()),
    path("tenants/<int:tenant_id>/managed-profiles/<str:entity_type>/<int:entity_id>/read-back/", ManagedProfileReadBackView.as_view()),
    path("tenants/<int:tenant_id>/editorial-tags/<str:entity_type>/<int:entity_id>/read-back/", ProfileTagReadBackView.as_view()),
    path("tenants/<int:tenant_id>/editorial-tags/", EditorialTagContextView.as_view()),
    path("tenants/<int:tenant_id>/editorial-tags/<str:entity_type>/<int:entity_id>/", ProfileEditorialTagsView.as_view()),
    path("auth/access-management/", ManagementContextView.as_view()),
    path("auth/access-management/domains/<int:domain_id>/tenants/<int:tenant_id>/memberships/", MembershipManagementView.as_view()),
    path("auth/access-management/domains/<int:domain_id>/agreements/", AgreementPublicationView.as_view()),
    path("auth/access-management/domains/<int:domain_id>/acceptances/", OwnAcceptanceView.as_view()),
    path("auth/access-management/acceptances/<int:acceptance_id>/revoke/", OwnRevocationView.as_view()),
    path("auth/csrf/", CsrfTokenView.as_view(), name="auth-csrf"),
    path("auth/session/", SessionView.as_view(), name="auth-session"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("", include(router.urls)),
    path("tenants/<int:tenant_id>/", include(tenant_router.urls)),
]

# ADR-012 reference actions, independently disabled by default.
from .place_views import PlaceCatalogView,PlaceContextView,PlaceReadBackView,PlaceProviderLookupView,PlaceCorrectionView,PlaceGovernView
urlpatterns += [
    path('tenants/<int:tenant_id>/places/context/',PlaceContextView.as_view(),name='place-context'),
    path('tenants/<int:tenant_id>/places/read-back/',PlaceReadBackView.as_view(),name='place-read-back'),
    path('tenants/<int:tenant_id>/places/source-lookup/',PlaceProviderLookupView.as_view(),name='place-source-lookup'),
    path('tenants/<int:tenant_id>/places/<int:place_id>/correction/',PlaceCorrectionView.as_view(),name='place-correction'),
    path('tenants/<int:tenant_id>/places/<int:place_id>/govern/',PlaceGovernView.as_view(),name='place-govern'),
    path('tenants/<int:tenant_id>/places/',PlaceCatalogView.as_view(),name='place-catalog'),
]

from .place_relation_views import PlaceProfileView,PlaceProfileReadBackView
urlpatterns += [
    path('tenants/<int:tenant_id>/place-profiles/<str:entity_type>/<int:entity_id>/',PlaceProfileView.as_view(),name='place-profile'),
    path('tenants/<int:tenant_id>/place-profiles/<str:entity_type>/<int:entity_id>/read-back/',PlaceProfileReadBackView.as_view(),name='place-profile-read-back'),
]

from .geography_views import GeographicRulesView,GeographicReadBackView,GeographicSuggestionsView
urlpatterns += [
    path('tenants/<int:tenant_id>/places/geography/rules/',GeographicRulesView.as_view(),name='place-geographic-rules'),
    path('tenants/<int:tenant_id>/places/geography/read-back/',GeographicReadBackView.as_view(),name='place-geographic-read-back'),
    path('tenants/<int:tenant_id>/places/geography/suggestions/',GeographicSuggestionsView.as_view(),name='place-geographic-suggestions'),
]

from crm.import_image_preparation_views import ImageCandidatePreviewView, ImageRenewalView, ImageApprovalView, ImagePreparationView, ImageRenditionView
from crm.import_analysis_views import SearchSelectionView, AnalysisReadBackView, AnalysisResultView, AnalysisView
from crm.import_review_views import ReviewOfficialSiteView, ReviewModelView
from crm.import_review_views import (ReviewProfileSearchView, ReviewCandidateView, ReviewQueueView,
                                     ReviewReadBackView, ReviewSiteSearchView, ReviewRegistrySearchView, ReviewPlaceLookupView)
from .import_v2_views import DraftContextView,DraftListView,DraftDetailView,DraftSourceView,DraftReadBackView,DraftCreateReadBackView,DraftDownloadView
urlpatterns += [
 path('tenants/<int:tenant_id>/import-v2/context/',DraftContextView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/',DraftListView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/create-read-back/',DraftCreateReadBackView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/download/<str:artifact>/',DraftDownloadView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/',DraftDetailView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/source/',DraftSourceView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/read-back/',DraftReadBackView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/analysis/selection/', SearchSelectionView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/analysis/', AnalysisView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/analysis/results/', AnalysisResultView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/analysis/images/<int:ordinal>/', ImagePreparationView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/analysis/images/<int:ordinal>/renew/', ImageRenewalView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/analysis/images/<int:ordinal>/approve/', ImageApprovalView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/analysis/images/<int:ordinal>/preview/<int:preparation_id>/<str:variant>/', ImageRenditionView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/analysis/images/<int:ordinal>/candidate-preview/<str:candidate_ref>/', ImageCandidatePreviewView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/analysis/read-back/', AnalysisReadBackView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/final/', FinalView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/result/', ResultView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/report/', ReportView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/review/<int:ordinal>/crm-search/', ReviewProfileSearchView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/review/', ReviewQueueView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/review/<int:ordinal>/', ReviewCandidateView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/review/<int:ordinal>/site-search/', ReviewSiteSearchView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/review/<int:ordinal>/registry-search/', ReviewRegistrySearchView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/review/<int:ordinal>/place-lookup/', ReviewPlaceLookupView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/review/<int:ordinal>/official-site/', ReviewOfficialSiteView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/review/<int:ordinal>/model/', ReviewModelView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/review/<int:ordinal>/read-back/', ReviewReadBackView.as_view()),
]

urlpatterns += [
 path('tenants/<int:tenant_id>/import-v2/history/', HistoryView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/history/<int:job_id>/', HistoryView.as_view()),
 path('tenants/<int:tenant_id>/import-v2/history/<int:job_id>/<str:kind>/', HistoryReportView.as_view()),
 path('tenants/<int:tenant_id>/managed-export-jobs/', ManagedExportView.as_view()),
 path('tenants/<int:tenant_id>/managed-export-jobs/<int:job_id>/', ManagedExportView.as_view()),
]

from .import_v2_views import RetentionActionView
urlpatterns += [
    path('tenants/<int:tenant_id>/import-v2/jobs/<int:job_id>/retention/',RetentionActionView.as_view()),
]
