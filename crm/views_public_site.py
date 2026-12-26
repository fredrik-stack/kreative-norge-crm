import random

from django.conf import settings
from django.db.models import Q
from django.shortcuts import redirect
from django.utils.text import slugify
from django.views import View
from django.views.generic import DetailView, ListView

from .models import Tag
from .services.public_actor_identity import public_actors, public_actor_by_org_number
from .services.canonical_public import (
    filter_public, prefetch_tags, public_tags, public_tag_catalog, target_mode, prefetch_site_people,
)
from .services.images.projection import (
    prefetch_public_image_projection,
    project_public_image,
)
from .services.images.public_urls import build_public_fallback_url
from .services.public_metadata import (
    build_public_actor_list_metadata,
    build_public_actor_metadata,
)


CATEGORY_ORDER = [
    "Musikk",
    "Film",
    "Kunst & Design",
    "Scenekunst",
    "Kreativ teknologi",
    "Litteratur",
]

SUBCATEGORY_ORDER = [
    "Artister & Band",
    "Konsertarrangører",
    "Musikere",
    "Musikkbransjen",
    "Produsent",
    "Regi & Manus",
    "Foto/ Lys",
    "Filmlyd",
    "Filmproduksjon",
    "Visuell kunst",
    "Grafisk design",
    "Klesdesign",
    "Teater",
    "Dans",
]

CATEGORY_OPTIONS = [{"name": name, "slug": slugify(name)} for name in CATEGORY_ORDER]
SUBCATEGORY_OPTIONS = [{"name": name, "slug": slugify(name)} for name in SUBCATEGORY_ORDER]


class PublicActorListView(ListView):
    template_name = "crm/public_actor_list.html"
    context_object_name = "actors"

    def get_queryset(self):
        qs = (
            public_actors()
            .prefetch_related("categories", "subcategories__category")
            .order_by("name")
        )

        qs = filter_public(prefetch_site_people(prefetch_tags(qs)), self.request.GET)
        if settings.PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED:
            return prefetch_public_image_projection(qs)
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["query"] = (self.request.GET.get("q") or "").strip()
        context["selected_tag"] = (self.request.GET.get("tag") or "").strip()
        context["selected_category"] = (self.request.GET.get("category") or "").strip()
        context["selected_subcategory"] = (self.request.GET.get("subcategory") or "").strip()
        tags = list(public_tag_catalog()) if target_mode() else dedupe_tags(
            Tag.objects.filter(organizations__is_published=True)
            .order_by("name")
            .distinct()
        )
        random.shuffle(tags)

        for actor in context["actors"]:
            actor.public_tags = public_tags(actor)
            from crm.services.place_public import credits
            actor.public_place_credits=credits(actor)

        context["available_tags"] = tags
        context["available_categories"] = CATEGORY_OPTIONS
        context["available_subcategories"] = SUBCATEGORY_OPTIONS
        context["active_filter_summary"] = build_filter_summary(
            query=context["query"],
            category_slug=context["selected_category"],
            subcategory_slug=context["selected_subcategory"],
            tag_slug=context["selected_tag"],
        )
        if settings.PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED:
            for actor in context["actors"]:
                actor.public_image_projection = project_public_image(actor).projection
            context["public_image_fallback_square_url"] = build_public_fallback_url(
                "square"
            )
            context["public_head"] = build_public_actor_list_metadata()
        return context


class PublicActorDetailView(DetailView):
    template_name = "crm/public_actor_detail.html"
    context_object_name = "actor"
    pk_url_kwarg = "actor_id"

    def get_queryset(self):
        queryset = (
            public_actors()
            .prefetch_related("categories", "subcategories__category")
            .order_by("name")
        )
        queryset = prefetch_site_people(prefetch_tags(queryset))
        if settings.PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED:
            return prefetch_public_image_projection(queryset)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["actor"].public_tags = public_tags(context["actor"])
        from crm.services.place_public import credits
        context["place_credits"]=credits(context["actor"],include_people=True)
        from crm.services.contact_public import target_mode as contacts_target, target_people
        context['contact_projection_active'] = contacts_target()
        if context['contact_projection_active']:
            actor = context["actor"]
            layout = settings.PUBLIC_CONTACT_LAYOUT.get((actor.sharing_domain_id, actor.pk))
            context["preserve_blank_contact_list"] = layout == ()
            context["contact_people"] = target_people(actor, html=True, edge_order=layout or ())
        if settings.PUBLIC_IMAGE_PUBLIC_CUTOVER_ENABLED:
            projection = project_public_image(context["actor"]).projection
            context["actor"].public_image_projection = projection
            context["public_image_fallback_square_url"] = build_public_fallback_url(
                "square"
            )
            context["public_head"] = build_public_actor_metadata(
                context["actor"], projection
            )
        return context


class PublicActorLegacyDetailRedirectView(View):
    def get(self, request, org_number: str, *args, **kwargs):
        actor = public_actor_by_org_number(public_actors().only("pk"), org_number)
        return redirect("public-actor-detail", actor_id=actor.pk, permanent=True)


def dedupe_tags(tags):
    unique_tags = []
    seen_names = set()
    for tag in tags:
        key = tag.name.strip().lower()
        if key in seen_names:
            continue
        seen_names.add(key)
        unique_tags.append(tag)
    return unique_tags


def build_filter_summary(*, query: str, category_slug: str, subcategory_slug: str, tag_slug: str) -> str | None:
    parts: list[str] = []
    if query:
        parts.append(f'søk "{query}"')
    if category_slug:
        parts.append(f"hovedkategori {humanize_slug(category_slug)}")
    if subcategory_slug:
        parts.append(f"underkategori {humanize_slug(subcategory_slug)}")
    if tag_slug:
        parts.append(f"tag {humanize_slug(tag_slug)}")
    if not parts:
        return None
    return "Viser filtrerte aktører basert på " + ", ".join(parts) + "."


def humanize_slug(value: str) -> str:
    return value.replace("-", " ")
