# crm/views_public.py
from django.conf import settings
from django.db.models import Prefetch
from rest_framework.permissions import AllowAny
from rest_framework.viewsets import ReadOnlyModelViewSet
from rest_framework.generics import get_object_or_404
from drf_spectacular.utils import extend_schema

from .models import OrganizationPerson, PersonContact
from .serializers_public import PublicActorSerializer
from .services.images.projection import prefetch_public_image_projection
from .services.public_actor_identity import public_actors, public_actor_by_org_number
from .services.canonical_public import prefetch_tags, filter_public, target_mode


class PublicActorPublicViewSet(ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = PublicActorSerializer

    lookup_field = "org_number"
    lookup_url_kwarg = "org_number"

    def get_queryset(self):
        queryset = public_actors().order_by("name")
        public_contacts = PersonContact.objects.filter(is_public=True).order_by(
            "type", "value"
        )
        public_people = (
            OrganizationPerson.objects.filter(status="ACTIVE", publish_person=True)
            .select_related("person")
            .order_by("person__full_name", "person_id")
            .prefetch_related(
                Prefetch(
                    "person__contacts",
                    queryset=public_contacts,
                    to_attr="_public_contacts",
                )
            )
        )
        from crm.services.place_public import prefetch_person_edges
        public_people=prefetch_person_edges(public_people)
        if target_mode():
            # Personal legacy notes/raw contact fields are unnecessary here.
            public_people = public_people.only(
                "pk", "organization_id", "person_id", "status", "publish_person", "role", "title", "sharing_domain_id", "person__sharing_domain_id",
                "person__id", "person__full_name", "person__title", "person__municipality",
            )
            if self.action == "list":
                queryset = filter_public(queryset, self.request.query_params)
        if settings.CONTACT_PUBLIC_PROJECTION_ENABLED is True:
            from crm.services.contact_public import prefetch_people
            queryset = prefetch_people(prefetch_tags(queryset)).prefetch_related('categories', 'subcategories__category')
        else:
            queryset = prefetch_tags(queryset).prefetch_related(
            "categories",
            "subcategories__category",
            Prefetch(
                "org_people",
                queryset=public_people,
                to_attr="_public_people_links",
            ),
            )
        if settings.PUBLIC_IMAGE_API_SCHEMA_ENABLED:
            return prefetch_public_image_projection(queryset)
        return queryset

    def get_object(self):
        queryset = self.filter_queryset(self.get_queryset())
        if "canonical_id" in self.kwargs:
            actor = get_object_or_404(queryset, pk=self.kwargs["canonical_id"])
        else:
            actor = public_actor_by_org_number(queryset, self.kwargs["org_number"])
        self.check_object_permissions(self.request, actor)
        return actor

    @extend_schema(
        description="Read-only PUBLIC-liste: én rad per publisert Organization, canonical_id=PK. Legacy tags før kontrollert cutover; shared tags bare bak canonical PUBLIC-gaten.",
    )
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)
