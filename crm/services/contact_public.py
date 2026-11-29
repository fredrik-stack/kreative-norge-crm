"""One relation-specific target projection for API, HTML and draft preview.

Legacy remains unchanged while no contact marker exists and flag is OFF.
A contact marker is one-way: flag rollback cannot reopen global publication.
"""
from django.conf import settings
from django.db.models import F
from crm.models import OrganizationPerson, ContactDomainAuthority
from crm.services.phone_writes import phone_dial_uri


def target_mode():
    from crm.services.canonical_public import target_mode as canonical_mode, PublicProjectionUnavailable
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


def project_people(*, actor_published, rows):
    """Only approved selected channels enter rows. No fallback or global flag."""
    if not actor_published:return []
    result=[]
    for row in rows:
        if row['status']!='ACTIVE' or row['publish_person'] is not True:continue
        seen=set();contacts=[]
        for channel in sorted(row['selected_contacts'],key=lambda c:(c['type'],c['value'])):
            identity=(channel['type'],channel['comparison_key'])
            if identity in seen:continue
            seen.add(identity)
            contacts.append({'type':channel['type'],'value':channel['value'],'dial_uri':phone_dial_uri(channel.get('normalized_value')) if channel['type']=='PHONE' else None})
        person={'full_name':row['full_name'],'municipality':row.get('municipality') or '', 'public_contacts':contacts}
        if row.get('title'):person['title']=row['title']
        if row.get('role'):person['role']=row['role']
        result.append(person)
    return result


def target_people(actor):
    if not actor.is_published or actor.sharing_domain_id is None:return []
    edges=OrganizationPerson.objects.filter(organization=actor,sharing_domain_id=actor.sharing_domain_id,person__sharing_domain_id=actor.sharing_domain_id,status='ACTIVE',publish_person=True).select_related('person').only('id','person_id','organization_id','status','publish_person','role','title','person__full_name','person__municipality').prefetch_related('contact_publications__contact').order_by('person__full_name','person_id')
    rows=[]
    for edge in edges:
        channels=[{'type':p.contact.type,'value':p.contact.value,'comparison_key':p.contact.comparison_key,'normalized_value':p.contact.normalized_value} for p in edge.contact_publications.all() if p.contact.person_id==edge.person_id]
        rows.append(dict(full_name=edge.person.full_name,municipality=edge.person.municipality,role=edge.role,title=edge.title,status=edge.status,publish_person=edge.publish_person,selected_contacts=channels))
    return project_people(actor_published=True,rows=rows)
