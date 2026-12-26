"""One relation-specific target projection for API, HTML and draft preview.

Legacy remains unchanged while no contact marker exists and flag is OFF.
A contact marker is one-way: flag rollback cannot reopen global publication.
"""
from django.conf import settings
from contextvars import ContextVar
from django.db.models import F, Prefetch
from crm.models import OrganizationPerson, ContactDomainAuthority, OrganizationPersonContactPublication
from crm.services.phone_writes import phone_dial_uri


_mode = ContextVar('contact_public_target', default=None)


def target_mode():
    from crm.services.canonical_public import target_mode as canonical_mode, PublicProjectionUnavailable
    mode=_mode.get()
    if mode is not None:return mode
    if settings.CONTACT_PUBLIC_PROJECTION_ENABLED is True:
        if not canonical_mode(): raise PublicProjectionUnavailable()
        return True
    if ContactDomainAuthority.objects.exists(): raise PublicProjectionUnavailable()
    return False


def validate_target():
    from crm.models import Organization
    from crm.services.canonical_public import PublicProjectionUnavailable
    if Organization.objects.filter(is_published=True,sharing_domain__contactdomainauthority__isnull=True).exists():
        raise PublicProjectionUnavailable()
    invalid=OrganizationPerson.objects.filter(organization__is_published=True,status='ACTIVE',publish_person=True).exclude(sharing_domain_id=F('organization__sharing_domain_id'),person__sharing_domain_id=F('organization__sharing_domain_id'))
    if invalid.exists(): raise PublicProjectionUnavailable()


def html_order_key(kind, primary, contact_id):
    """New contacts follow persisted ones, in their eventual insertion order."""
    return kind, not primary, contact_id is None, contact_id or 0


def _draft_order(channels):
    """Match the public API's database collation, including for unsaved values."""
    if len(channels) < 2:
        return channels
    types = [channel["type"] for channel in channels]
    if len(set(types)) == len(types):
        return sorted(channels, key=lambda channel: channel["type"])
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT position FROM unnest(%s::text[], %s::text[]) WITH ORDINALITY "
            "AS draft(kind, value, position) ORDER BY kind, value, position",
            [types, [channel["value"] for channel in channels]],
        )
        return [channels[index - 1] for index, in cursor.fetchall()]


def project_people(*, actor_published, rows, ordered=False):
    """Only approved selected channels enter rows. No fallback or global flag."""
    if not actor_published:return []
    result=[]
    for row in rows:
        if row['status']!='ACTIVE' or row['publish_person'] is not True:continue
        seen=set();contacts=[]
        channels = row['selected_contacts']
        for channel in (channels if ordered else _draft_order(channels)):
            identity=(channel['type'],channel['comparison_key'])
            if identity in seen:continue
            seen.add(identity)
            contacts.append({'type':channel['type'],'value':channel['value'],'dial_uri':phone_dial_uri(channel.get('normalized_value')) if channel['type']=='PHONE' else None})
        person={'full_name':row['full_name'],'municipality':row.get('municipality') or '', 'public_contacts':contacts}
        if 'structured_places'in row:person['structured_places']=row['structured_places']
        if row.get('title'):person['title']=row['title']
        if row.get('role'):person['role']=row['role']
        result.append(person)
    return result


def target_edges():
    choices=OrganizationPersonContactPublication.objects.select_related('contact').only('id','organization_person_id','contact_id','contact__person_id','contact__type','contact__value','contact__comparison_key','contact__normalized_value','contact__is_primary').order_by(
        'contact__type', 'contact__value', 'contact_id',
    )
    rows=OrganizationPerson.objects.filter(sharing_domain__isnull=False,sharing_domain_id=F('organization__sharing_domain_id'),person__sharing_domain_id=F('organization__sharing_domain_id'),status='ACTIVE',publish_person=True).select_related('person').only('id','person_id','organization_id','status','publish_person','sharing_domain_id','role','title','person__sharing_domain_id','person__full_name','person__municipality').prefetch_related(Prefetch('contact_publications',queryset=choices,to_attr='_contact_target_publications')).order_by('person__full_name','person_id')
    from crm.services.place_public import prefetch_person_edges
    return prefetch_person_edges(rows)


def prefetch_people(queryset):
    return queryset.prefetch_related(Prefetch('org_people',queryset=target_edges(),to_attr='_contact_target_edges'))


def target_people(actor, *, html=False, edge_order=()):
    if not actor.is_published or actor.sharing_domain_id is None:return []
    edges=getattr(actor,'_contact_target_edges',None)
    if edges is None:edges=target_edges().filter(organization=actor)
    if html and edge_order:
        positions = {edge_id: index for index, edge_id in enumerate(edge_order)}
        # Order only already published edges. New ones follow in API order.
        edges = sorted(edges, key=lambda edge: positions.get(edge.pk, len(positions)))
    rows=[]
    for edge in edges:
        edge.organization=actor
        publications = edge._contact_target_publications
        if html:
            # Preserve each surface's presentation without selecting extra channels.
            publications = sorted(publications, key=lambda p: html_order_key(
                p.contact.type, p.contact.is_primary, p.contact_id,
            ))
        channels=[{'type':p.contact.type,'value':p.contact.value,'comparison_key':p.contact.comparison_key,'normalized_value':p.contact.normalized_value} for p in publications if p.contact.person_id==edge.person_id]
        from crm.services import place_public
        rows.append(dict(full_name=edge.person.full_name,municipality=place_public.person_text(edge)if settings.STRUCTURED_PLACE_PUBLIC_ENABLED is True else edge.person.municipality,role=edge.role,title=edge.title,status=edge.status,publish_person=edge.publish_person,selected_contacts=channels,**({'structured_places':place_public.person_places(edge)}if settings.STRUCTURED_PLACE_PUBLIC_ENABLED is True else {})))
    return project_people(actor_published=True,rows=rows,ordered=True)
