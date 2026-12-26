"""Shared text-only projection. Explicit public links; legacy until approved cutover."""
from django.conf import settings
from contextvars import ContextVar
_mode=ContextVar("place_public_mode",default=None)
_cache=ContextVar("place_public_cache",default=None)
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
    domain=entity.sharing_domain_id
    if domain is None:return False
    cache=_cache.get()
    if cache is None:return PlaceDomainAuthority.objects.filter(sharing_domain_id=domain).exists()
    if domain not in cache['authority']:cache['authority'][domain]=PlaceDomainAuthority.objects.filter(sharing_domain_id=domain).exists()
    return cache['authority'][domain]


def project(entity,kind):
    if not enabled():return []
    return _project(entity,kind)


def _project(entity,kind):
    if entity.sharing_domain_id is None:return []
    model=OrganizationPlace if kind=='organization'else PersonPlace
    cache=_cache.get();key=(kind,entity.pk,entity.sharing_domain_id)
    if cache is not None and key in cache['projections']:return cache['projections'][key]
    rows=getattr(entity,'_public_place_links',None)
    if rows is None:rows=link_query(model).filter(**{kind+'_id':entity.pk},sharing_domain_id=entity.sharing_domain_id)
    result=project_links(entity.sharing_domain_id, rows)
    if cache is not None:cache['projections'][key]=result
    return result


def project_links(domain, rows):
    """Use the same PUBLIC rules for stored links and uncommitted import choices."""
    result=[];seen=set()
    for row in rows:
        if row.sharing_domain_id!=domain or not row.active or not row.is_public:continue
        place=row.place;seen_chain=set()
        while place.status=='REDIRECTED':
            if place.pk in seen_chain or len(seen_chain)>=20:raise PublicProjectionUnavailable()
            seen_chain.add(place.pk);place=place.redirect_to
        if place.status!='ACTIVE':continue
        pair=(place.pk,row.role)
        if pair in seen:continue
        seen.add(pair)
        label=', '.join(dict.fromkeys(v for v in (place.name,place.region,place.country_code if place.country_code!='NO'else'')if v))
        result.append({'place_id':place.pk,'name':place.name,'country_code':place.country_code,'kind':place.kind,'region':place.region,'municipality':place.municipality,'role':row.role,'is_primary':row.is_primary,'label':label,'attributions':attributions(place)})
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



def link_query(model):
    # Redirect closure is bounded by the same registry contract; all FKs and
    # source identities are loaded in batches, including redirected targets.
    related=['place'+('__redirect_to'*depth)for depth in range(21)]
    return model.objects.filter(active=True,is_public=True).select_related(*related).prefetch_related(*[path+'__sources'for path in related]).order_by('-is_primary','pk')


def prefetch_actors(queryset):
    if settings.STRUCTURED_PLACE_PUBLIC_ENABLED is not True:return queryset
    from django.db.models import Prefetch
    return queryset.prefetch_related(Prefetch('structured_places',queryset=link_query(OrganizationPlace),to_attr='_public_place_links'))


def prefetch_person_edges(queryset):
    if settings.STRUCTURED_PLACE_PUBLIC_ENABLED is not True:return queryset
    from django.db.models import Prefetch
    return queryset.prefetch_related(Prefetch('person__structured_places',queryset=link_query(PersonPlace),to_attr='_public_place_links'))


def attributions(place):
    if place.verification!='SOURCE':return []
    namespaces={r.namespace for r in place.sources.all()}
    result=[]
    if any(ns.startswith('SSB_KLASS_')for ns in namespaces):result.append({'label':'SSB Klass','url':'https://data.ssb.no/api/klass/v1/api-guide.html','license':'CC BY 4.0'})
    if any(ns.startswith('KARTVERKET_SSR_')for ns in namespaces):result.append({'label':'© Kartverket','url':'https://www.kartverket.no','license':'CC BY 4.0'})
    return result


def credits(actor,include_people=False):
    rows=actor_places(actor)
    if include_people:
        edges=getattr(actor,'_contact_target_edges',None)
        if edges is None:edges=getattr(actor,'_public_people_links',None)
        if edges is None:edges=actor.org_people.all()
        for edge in edges:
            edge.organization=actor
            rows=rows+person_places(edge)
    result=[]
    for row in rows:
        for credit in row['attributions']:
            if credit not in result:result.append(credit)
    return result


def preview_person(person,actor,relation):
    # Called only inside the existing private, freshly authorized contact
    # transaction. Draft publication choices replace the edge, never the data.
    if settings.STRUCTURED_PLACE_PUBLIC_ENABLED is not True:
        if authoritative(person):
            from crm.services.contact_writes import ContactWriteError
            raise ContactWriteError('PLACE_PUBLIC_UNAVAILABLE')
        return {'municipality':person.municipality}
    allowed=actor.is_published and relation['status']=='ACTIVE'and relation['publish_person']and person.sharing_domain_id is not None and person.sharing_domain_id==actor.sharing_domain_id
    rows=_project(person,'person')if allowed else []
    return {'municipality':'; '.join(r['label']for r in rows)if authoritative(person)else person.municipality,'structured_places':rows}
