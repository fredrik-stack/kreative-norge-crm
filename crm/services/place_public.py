"""Shared text-only projection. Explicit public links; legacy until approved cutover."""
from django.conf import settings
from contextvars import ContextVar
_mode=ContextVar("place_public_mode",default=None)
from crm.models import OrganizationPlace,PersonPlace,PlaceDomainAuthority
from crm.services import places
from crm.services.canonical_public import PublicProjectionUnavailable


def enabled():
    mode=_mode.get()
    if mode is False:return False
    if settings.STRUCTURED_PLACE_PUBLIC_ENABLED is not True:
        if PlaceDomainAuthority.objects.exists():raise PublicProjectionUnavailable()
        return False
    from crm.services.canonical_public import target_mode
    if not target_mode():raise PublicProjectionUnavailable()
    return True


def authoritative(entity):
    return entity.sharing_domain_id is not None and PlaceDomainAuthority.objects.filter(sharing_domain_id=entity.sharing_domain_id).exists()


def project(entity,kind):
    if not enabled():return []
    if entity.sharing_domain_id is None:return []
    model=OrganizationPlace if kind=='organization'else PersonPlace
    rows=model.objects.filter(**{kind+'_id':entity.pk},sharing_domain_id=entity.sharing_domain_id,active=True,is_public=True).select_related('place').order_by('-is_primary','pk')
    result=[];seen=set()
    for row in rows:
        try:place=places.resolve(row.place)
        except places.PlaceError:raise PublicProjectionUnavailable() from None
        if place.status!='ACTIVE':continue
        key=(place.pk,row.role)
        if key in seen:continue
        seen.add(key)
        label=', '.join(dict.fromkeys(v for v in (place.name,place.region,place.country_code if place.country_code!='NO'else'')if v))
        result.append({'place_id':place.pk,'name':place.name,'country_code':place.country_code,'kind':place.kind,'region':place.region,'municipality':place.municipality,'role':row.role,'is_primary':row.is_primary,'label':label})
    return result


def actor_places(actor):
    return project(actor,'organization')if actor.is_published else []


def actor_text(actor):
    if enabled()and authoritative(actor):return '; '.join(row['label']for row in actor_places(actor))
    return actor.municipalities


def person_places(edge):
    if not enabled():return []
    if not edge.organization.is_published or edge.status!='ACTIVE'or not edge.publish_person or edge.sharing_domain_id is None or edge.sharing_domain_id!=edge.person.sharing_domain_id or edge.sharing_domain_id!=edge.organization.sharing_domain_id:return []
    return project(edge.person,'person')


def person_text(edge):
    if enabled()and authoritative(edge.person):return '; '.join(row['label']for row in person_places(edge))
    return edge.person.municipality


def search_predicate(queryset,query):
    from django.db.models import Exists,OuterRef,Q
    from crm.models import Place
    queryset=queryset.annotate(_place_cutover=Exists(PlaceDomainAuthority.objects.filter(sharing_domain_id=OuterRef('sharing_domain_id'))))
    ids=set(Place.objects.filter(status='ACTIVE').filter(Q(name__icontains=query)|Q(region__icontains=query)|(Q(country_code__icontains=query)&~Q(country_code='NO'))).values_list('pk',flat=True))
    for _ in range(21):
        aliases=set(Place.objects.filter(status='REDIRECTED',redirect_to_id__in=ids).values_list('pk',flat=True))
        if aliases<=ids:break
        ids|=aliases
    links=OrganizationPlace.objects.filter(organization_id=OuterRef('pk'),sharing_domain_id=OuterRef('sharing_domain_id'),active=True,is_public=True,place_id__in=ids)
    queryset=queryset.annotate(_public_place_match=Exists(links))
    return queryset,Q(_public_place_match=True)|(Q(_place_cutover=False)&Q(municipalities__icontains=query))
