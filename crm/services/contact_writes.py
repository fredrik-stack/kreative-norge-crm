"""Inactive ADR-005 atomic contact aggregate. No legacy writes or implicit mapping.

KEEP, CLEAR and DELETE are explicit. Operation UUIDs are never blindly replayed.
Authorization and aggregate tokens are checked inside one durable PG boundary.
"""
from contextlib import contextmanager
from uuid import UUID
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.db import connection, transaction, DatabaseError, InterfaceError
from django.utils import timezone
from crm.models import (Person, PersonContact, Organization, OrganizationPerson,
    OrganizationPersonContactPublication as Publication, ContactDomainAuthority,
    ContactWriteCommit, OrganizationTenantAssignment)
from crm.services import canonical_writer as core, shared_editorial_tags as locks, sharing_access as access
from crm.services.contact_identity import contact_identity
from crm.services.domain_backfill import _hash


class ContactWriteError(Exception):
    pass


def enabled(domain):
    if not all(getattr(settings, n) is True for n in ('CONTACT_WRITER_ENABLED', 'STRICT_TENANT_ACCESS_ENABLED', 'SHARING_ACCESS_ENABLED', 'CANONICAL_WRITER_ENABLED')):
        raise ContactWriteError('CONTACT_WRITER_DISABLED')
    if not ContactDomainAuthority.objects.filter(sharing_domain_id=domain).exists():
        raise ContactWriteError('CONTACT_MAPPING_REQUIRED')


@contextmanager
def boundary(domain):
    enabled(domain)
    # Reuse the durable READ COMMITTED boundary and error redaction from 6A.
    with core._boundary():
        # Domain-first writers elsewhere acquire the same domain row. Table
        # fences here would reverse lock order and deadlock unrelated writers.
        yield


def _person_context(ctx, capability):
    if ctx.get('entity_type') != 'person':
        raise ContactWriteError('INVALID_SCOPE')
    return locks.lock_context(ctx, capability)


def _snapshot(person, ctx):
    # Bind a new or changed actor connection to the same *public* place
    # labels seen in Editor. Never fall back to the private place search text.
    projection = {}
    if settings.STRUCTURED_PLACE_PUBLIC_ENABLED and settings.PLACE_READ_ENABLED:
        from . import place_public
        from crm.models import PersonPlace
        if place_public.authoritative(person):
            links = place_public.link_query(PersonPlace).filter(
                person_id=person.pk, sharing_domain_id=ctx["sharing_domain_id"])
            projection["public_places"] = [p["label"] for p in
                place_public.project_links(ctx["sharing_domain_id"], links)]
    return {**projection, 'person': Person.objects.filter(pk=person.pk).values('full_name', 'canonical_write_stamp').get(),
        'contacts': list(PersonContact.objects.filter(person=person).order_by('pk').values('id', 'tenant_id', 'type', 'value', 'comparison_key', 'normalized_value', 'normalization_region', 'is_primary', 'is_public')),
        'relations': list(OrganizationPerson.objects.filter(person=person).order_by('pk').values('id', 'tenant_id', 'sharing_domain_id', 'organization_id', 'status', 'publish_person', 'role', 'title')),
        'publications': list(Publication.objects.filter(organization_person__person=person).order_by('pk').values_list('id', 'organization_person_id', 'contact_id')),
        'commit': ContactWriteCommit.objects.filter(
            Q(tenant_id=ctx["tenant_id"]) | ~Q(office_only=True), person_id=person.pk
        ).order_by('-pk').values_list('pk', flat=True).first() or 0,
        'scope': {k: ctx[k] for k in ('tenant_id', 'sharing_domain_id', 'entity_id', 'assignment_id')}}


def _token(state):
    return _hash(state)


def _actor_context(actor_id, ctx):
    assignment = OrganizationTenantAssignment.objects.filter(organization_id=actor_id, tenant_id=ctx['tenant_id']).values_list('pk', flat=True).first()
    if assignment is None:
        raise ContactWriteError('ACTOR_ASSIGNMENT_REQUIRED')
    return {**ctx, 'entity_type': 'organization', 'entity_id': actor_id, 'assignment_id': assignment}


def _authorize_actor(actor_id, ctx, *, publication=False):
    actor_ctx = _actor_context(actor_id, ctx)
    actor, _ = locks.lock_context(actor_ctx, access.Capability.READ_PRIVATE_OVERLAY)
    actor = Organization.objects.get(pk=actor.pk)
    capability = access.Capability.EDIT_PUBLISHED_CORE if actor.is_published else access.Capability.EDIT_SHARED_CORE
    decision = access.assess_access(**actor_ctx, capability=access.Capability.PUBLISH if publication else capability)
    if not decision.allowed:
        raise ContactWriteError(decision.code)
    return actor


def office_emails(ctx, people):
    """Latest explicit decision per relationship, never inherited from another office."""
    choices = {}
    receipts = ContactWriteCommit.objects.filter(
        tenant_id=ctx["tenant_id"], sharing_domain_id=ctx["sharing_domain_id"],
        person_id__in=people, office_emails__isnull=False,
    ).order_by("-pk").values_list("office_emails", flat=True)
    for receipt in receipts:
        for edge, ids in receipt.items():
            choices.setdefault(int(edge), ids)
    return choices


def _visible_state(person, ctx):
    state = _snapshot(person, ctx)
    from .organization_archive import visible_assignments
    own_actor_ids = set(visible_assignments().filter(tenant_id=ctx['tenant_id'], organization__sharing_domain_id=ctx['sharing_domain_id']).values_list('organization_id', flat=True))
    relations = [r for r in state['relations'] if r['organization_id'] in own_actor_ids]
    ids = {r['id'] for r in relations}
    # No foreign tenant working data or legacy profile fields are serialized.
    contacts = [{k: r[k] for k in ('id', 'type', 'value', 'normalization_region', 'is_primary')} for r in state['contacts']]
    choices = office_emails(ctx, [person.pk])
    emails = {channel["id"] for channel in contacts if channel["type"] == "EMAIL"}
    for r in relations:
        r["preferred_email_ids"] = [pk for pk in choices.get(r["id"], ()) if pk in emails]
        r.pop('tenant_id'); r.pop('sharing_domain_id')
        r['public_contact_ids'] = [c for _, edge, c in state['publications'] if edge == r['id']]
        r['organization_name'] = Organization.objects.only('name').get(pk=r['organization_id']).name
    return {'full_name': state['person']['full_name'], 'contacts': contacts, 'relations': relations,
        'public_places': state.get('public_places', []),
        'revision': _token(_snapshot(person, ctx)),
        'actors': list(Organization.objects.filter(pk__in=own_actor_ids).order_by('name','pk').values('id','name','is_published')),
        'can_write': access.assess_access(**ctx, capability=access.Capability.EDIT_SHARED_CORE).allowed}


def read_contact_profile(**ctx):
    with boundary(ctx['sharing_domain_id']):
        person, _ = _person_context(ctx, access.Capability.READ_PRIVATE_OVERLAY)
        return _visible_state(person, ctx)


def _operation_id(value):
    try:
        result = UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ContactWriteError('INVALID_OPERATION_ID') from None
    if result.version != 4:
        raise ContactWriteError('INVALID_OPERATION_ID')
    return result


def _parse_channels(patch, state):
    if not isinstance(patch, dict) or patch.get('action') not in ('KEEP', 'EDIT', 'CLEAR'):
        raise ContactWriteError('INVALID_CONTACT_PATCH')
    action = patch['action']
    if action in ('KEEP', 'CLEAR'):
        if set(patch) != {'action'}: raise ContactWriteError('INVALID_CONTACT_PATCH')
        return None if action == 'KEEP' else []
    if set(patch) != {'action','rows'} or not isinstance(patch['rows'], list) or len(patch['rows']) > 100:
        raise ContactWriteError('INVALID_CONTACT_PATCH')
    old = {r['id']: r for r in state['contacts']}; seen_ids = set(); seen_keys = set(); keys = set(); primaries = set(); result=[]
    for row in patch['rows']:
        if not isinstance(row, dict) or set(row) != {'key','id','type','value','region','is_primary','action'}:
            raise ContactWriteError('INVALID_CONTACT_ROW')
        if not isinstance(row['key'], str) or not row['key'] or len(row['key']) > 64 or row['key'] in keys:
            raise ContactWriteError('INVALID_CONTACT_KEY')
        keys.add(row['key']); row_id = row['id']
        if row_id is not None and (type(row_id) is not int or row_id not in old or row_id in seen_ids):
            raise ContactWriteError('INVALID_CONTACT_ID')
        if row_id is not None: seen_ids.add(row_id)
        if row['action'] == 'DELETE':
            if row_id is None: raise ContactWriteError('INVALID_CONTACT_ID')
            continue
        if row['action'] not in ('KEEP','SET') or (row['action']=='KEEP' and row_id is None):
            raise ContactWriteError('INVALID_CONTACT_ACTION')
        if row['action']=='KEEP':
            source=old[row_id]
            if any(row[k]!=source[k] for k in ('type','value','is_primary')) or row['region']!=source['normalization_region']:
                raise ContactWriteError('KEEP_MUST_PRESERVE_CONTACT')
            result.append({**source, 'key':row['key']}); continue
        if type(row['is_primary']) is not bool or (row_id and row['type']!=old[row_id]['type']):
            raise ContactWriteError('INVALID_CONTACT_TYPE_OR_PRIMARY')
        if row['region'] is not None and not isinstance(row['region'], str):
            raise ContactWriteError('INVALID_CONTACT_REGION')
        try: identity=contact_identity(row['type'],row['value'],region=row['region'])
        except (ValidationError, ValueError): raise ContactWriteError('INVALID_CONTACT_VALUE') from None
        result.append({'id':row_id, 'key':row['key'],'type':row['type'],'is_primary':row['is_primary'],**identity})
    if seen_ids != set(old): raise ContactWriteError('EXPLICIT_CONTACT_DELETE_REQUIRED')
    for row in result:
        identity=(row['type'],row['comparison_key'])
        if identity in seen_keys: raise ContactWriteError('DUPLICATE_CONTACT')
        seen_keys.add(identity)
        if row['is_primary']:
            if row['type'] in primaries: raise ContactWriteError('MULTIPLE_PRIMARY_CONTACTS')
            primaries.add(row['type'])
    return result


def write_contact_profile(*, expected_revision, operation_id, full_name, contact_patch, relation_patch,
                          confirmed_public, profile_patch=None, expected_public=None, **ctx):
    operation_id=_operation_id(operation_id)
    if not isinstance(expected_revision,str) or type(confirmed_public) is not bool:
        raise ContactWriteError('INVALID_REVISION_OR_CONFIRMATION')
    if not isinstance(relation_patch,list) or len(relation_patch)>100:
        raise ContactWriteError('INVALID_RELATION_PATCH')
    with boundary(ctx['sharing_domain_id']):
        return _write_locked(expected_revision=expected_revision,operation_id=operation_id,full_name=full_name,contact_patch=contact_patch,relation_patch=relation_patch,confirmed_public=confirmed_public,profile_patch=profile_patch,expected_public=expected_public,**ctx)


def _write_locked(*, expected_revision, operation_id, full_name, contact_patch, relation_patch, confirmed_public, created_person=False,
                  profile_patch=None, expected_public=None, **ctx):
    person,decision=_person_context(ctx,access.Capability.EDIT_SHARED_CORE)
    if ContactWriteCommit.objects.filter(operation_id=operation_id).exists():
        raise ContactWriteError('OPERATION_ALREADY_COMMITTED')
    before_state=_snapshot(person,ctx);before=_token(before_state)
    if expected_revision!=before: raise ContactWriteError('STALE_REVISION')
    try: Person._meta.get_field('full_name').clean(full_name,None)
    except ValidationError: raise ContactWriteError('INVALID_NAME') from None
    if not isinstance(full_name,str): raise ContactWriteError('INVALID_NAME')
    channels=_parse_channels(contact_patch,before_state)
    old_edges={r['organization_id']:r for r in before_state['relations']}
    seen=set(); edits=[]
    preferences = {}
    old_choices = office_emails(ctx, [person.pk])
    for patch in relation_patch:
        if not isinstance(patch,dict) or patch.get('action') not in ('KEEP','SET','DELETE','PERSON') or type(patch.get('organization_id')) is not int or patch['organization_id'] in seen:
            raise ContactWriteError('INVALID_RELATION_PATCH')
        actor_id=patch['organization_id'];seen.add(actor_id);old=old_edges.get(actor_id)
        if patch["action"] == "PERSON":
            # Person Editor may edit the title and preferred emails only.
            from .organization_archive import visible_assignments
            if (not old or set(patch) != {"organization_id", "action", "title", "preferred_email_keys"}
                    or not visible_assignments().filter(tenant_id=ctx["tenant_id"], organization_id=actor_id).exists()):
                raise ContactWriteError("INVALID_RELATION_PATCH")
            _authorize_actor(actor_id, ctx)
            keys = patch["preferred_email_keys"]
            if (not isinstance(keys, list) or len(keys) > 100 or not all(isinstance(k,str) for k in keys)
                    or len(set(keys)) != len(keys)):
                raise ContactWriteError("INVALID_OFFICE_EMAIL")
            preferences[old["id"]] = keys
            if patch["title"] == old["title"]:
                continue
            try:
                if patch["title"] is not None and not isinstance(patch["title"], str):
                    raise ValidationError("type")
                OrganizationPerson._meta.get_field("title").clean(patch["title"], None)
            except ValidationError:
                raise ContactWriteError("INVALID_ROLE_OR_TITLE") from None
            edits.append(patch)
            continue
        if patch['action'] in ('KEEP','DELETE'):
            if set(patch)!={'action','organization_id'} or old is None: raise ContactWriteError('INVALID_RELATION_PATCH')
            if patch['action']=='KEEP':continue
        else:
            if set(patch)!={'action','organization_id','role','title','status','publish_person','public_contact_keys'} or patch['status'] not in ('ACTIVE','INACTIVE') or type(patch['publish_person']) is not bool:
                raise ContactWriteError('INVALID_RELATION_PATCH')
            try:
                for field in ('role','title'): OrganizationPerson._meta.get_field(field).clean(patch[field],None)
            except ValidationError:raise ContactWriteError('INVALID_ROLE_OR_TITLE') from None
            if any(patch[k] is not None and not isinstance(patch[k],str) for k in ('role','title')):raise ContactWriteError('INVALID_ROLE_OR_TITLE')
            if not isinstance(patch['public_contact_keys'],list) or any(not isinstance(k,str) for k in patch['public_contact_keys']) or len(set(patch['public_contact_keys']))!=len(patch['public_contact_keys']):raise ContactWriteError('INVALID_PUBLIC_CHANNELS')
        edits.append(patch)
    # Contact/name changes can affect every published edge, including edges
    # not explicitly edited. Each affected actor must be assigned/authorized.
    affected={p['organization_id'] for p in edits}
    if channels is not None or full_name!=before_state['person']['full_name']:
        from .organization_archive import current_archives
        # An archived last-office link remains historical. Real public
        # links in any other office still require the original authorization.
        private_archive = set(current_archives().filter(
            tenant_id=ctx["tenant_id"], organization__is_published=False
        ).values_list("organization_id", flat=True))
        affected.update(r['organization_id'] for r in before_state['relations']
                        if r['publish_person'] and r['status']=='ACTIVE'
                        and r['organization_id'] not in private_archive)
    actors={i:_authorize_actor(i,ctx) for i in sorted(affected)}
    public_effect=any(a.is_published for a in actors.values())
    for patch in edits:
        old=old_edges.get(patch['organization_id'])
        if patch["action"] == "PERSON":
            continue
        old_selected={str(c) for _,edge,c in before_state['publications'] if old and edge==old['id']}
        if patch['action']=='DELETE' or old is None or patch.get('publish_person')!=old['publish_person'] or set(patch.get('public_contact_keys',[]))!=old_selected or (old['publish_person'] and patch.get('status')!=old['status']):
            _authorize_actor(patch['organization_id'],ctx,publication=True)
    if profile_patch is not None and public_effect and expected_public is None:
        raise ContactWriteError("STALE_REVISION")
    if expected_public is not None:
        if not isinstance(expected_public, list) or not all(
            isinstance(item, dict) and type(item.get("id")) is int for item in expected_public
        ):
            raise ContactWriteError("INVALID_PUBLIC_CONTEXT")
        current = [{"id": pk, "name": actors[pk].name} for pk in sorted(actors) if actors[pk].is_published]
        if current != expected_public:
            raise ContactWriteError("STALE_REVISION")
    if public_effect and not confirmed_public: raise ContactWriteError('GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED')
    # Release explicit choices first; deletion cannot silently unpublish an
    # unmentioned relation because PROTECT/CONTACT_IN_USE rejects it below.
    for patch in edits:
        old=old_edges.get(patch['organization_id'])
        if patch["action"] == "PERSON":
            continue
        if old: Publication.objects.filter(organization_person_id=old['id']).delete()
    by_key={str(r['id']):r['id'] for r in before_state['contacts']}
    if channels is not None:
        retained={r['id'] for r in channels if r['id'] is not None}
        deleted=set(by_key.values())-retained
        if Publication.objects.filter(contact_id__in=deleted).exists(): raise ContactWriteError('CONTACT_IN_USE')
        PersonContact.objects.filter(pk__in=deleted).delete()
        # Demote first so primary switches are legal under the unique index.
        PersonContact.objects.filter(person=person,is_primary=True).update(is_primary=False)
        PersonContact.objects.filter(person=person).update(comparison_key=None, normalized_value=None, normalization_region=None)
        by_key={}
        for row in channels:
            fields={k:row[k] for k in ('type','value','comparison_key','normalized_value','normalization_region','is_primary')}
            if row['id'] is None:
                channel=PersonContact.objects.create(person=person,tenant_id=person.tenant_id,is_public=False,**fields)
            else:
                PersonContact.objects.filter(pk=row['id']).update(**fields);channel=PersonContact.objects.get(pk=row['id'])
            by_key[row['key']]=channel.pk
    for patch in edits:
        old=old_edges.get(patch['organization_id'])
        if patch["action"] == "PERSON":
            OrganizationPerson.objects.filter(pk=old["id"]).update(title=patch["title"])
            continue
        if patch['action']=='DELETE':
            OrganizationPerson.objects.filter(pk=old['id']).delete();continue
        if any(key not in by_key for key in patch['public_contact_keys']):raise ContactWriteError('INVALID_PUBLIC_CHANNELS')
        fields={k:patch[k] for k in ('role','title','status','publish_person')}
        if old:
            OrganizationPerson.objects.filter(pk=old['id']).update(**fields);edge_id=old['id']
        else:
            edge=OrganizationPerson.objects.create(person=person,organization_id=patch['organization_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],**fields);edge_id=edge.pk
        Publication.objects.bulk_create([Publication(organization_person_id=edge_id,contact_id=by_key[k]) for k in patch['public_contact_keys']])
    if profile_patch is not None:
        _write_editor_fields(person, ctx, full_name, operation_id, profile_patch, created_person)
    elif full_name!=before_state['person']['full_name']:
        core._patch_locked(model=Person,fields=frozenset({'full_name'}),entity={'canonical_write_stamp':person.canonical_write_stamp},decision=decision,capability=access.Capability.EDIT_SHARED_CORE,expected_revision=core._revision('person',person.pk,ctx['sharing_domain_id'],{'canonical_write_stamp':person.canonical_write_stamp}),values={'full_name':full_name},context=ctx,operation_id=operation_id)
        person.refresh_from_db(fields=['canonical_write_stamp'])
    enabled(ctx['sharing_domain_id'])
    choices = {}
    if preferences:
        emails = set(PersonContact.objects.filter(person=person, type="EMAIL").values_list("pk",flat=True))
        for edge, keys in preferences.items():
            if any(by_key.get(key) not in emails for key in keys):
                raise ContactWriteError("INVALID_OFFICE_EMAIL")
            selected = [by_key[key] for key in keys]
            if selected != old_choices.get(edge, []):
                choices[str(edge)] = selected
    office_only = bool(choices and not created_person and not edits and channels is None
                       and full_name == before_state["person"]["full_name"])
    if not choices and not created_person and _token(_snapshot(person,ctx)) == before:
        raise ContactWriteError('NO_CHANGES')
    # The receipt's own ID participates in the token: even change-and-undo
    # invalidates an old draft. Allocate before hashing, insert atomically.
    with connection.cursor() as cursor:
        cursor.execute("SELECT nextval(pg_get_serial_sequence('crm_contactwritecommit','id'))")
        receipt_id=cursor.fetchone()[0]
    after_state=_snapshot(person,ctx);after_state['commit']=receipt_id;after=_token(after_state)
    ContactWriteCommit.objects.create(id=receipt_id,office_only=office_only,office_emails=choices or None,operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],assignment_id=ctx['assignment_id'],person_id=person.pk,agreement_id=decision.agreement_id,before_token=before,after_token=after,organization_ids=sorted(affected),created_person=created_person,publication_confirmed=confirmed_public,occurred_at=timezone.now())
    with connection.cursor() as cursor:cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
    return {'saved':True,'revision':after,'operation_id':str(operation_id)}


def read_back(*, operation_id, before_revision, **ctx):
    operation_id=_operation_id(operation_id)
    if not isinstance(before_revision, str) or len(before_revision) != 64:
        raise ContactWriteError('INVALID_REVISION')
    with boundary(ctx['sharing_domain_id']):
        person,_=_person_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        receipt=ContactWriteCommit.objects.filter(operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],assignment_id=ctx['assignment_id'],person_id=person.pk,before_token=before_revision).first()
        current=_token(_snapshot(person,ctx))
        return {'committed':receipt is not None,'current':receipt is not None and receipt.after_token==current,'revision':current}


def preview_contact(*, full_name, contact_patch, relation, **ctx):
    """Private draft only, using the same pure projection as PUBLIC. No writes."""
    from crm.services.contact_public import project_people
    if not isinstance(full_name, str) or not full_name.strip() or len(full_name)>255:
        raise ContactWriteError('INVALID_NAME')
    keys={'organization_id','title','role','status','publish_person','public_contact_keys'}
    if not isinstance(relation,dict) or set(relation)!=keys or type(relation['organization_id']) is not int:
        raise ContactWriteError('INVALID_RELATION_PATCH')
    if relation['status'] not in ('ACTIVE','INACTIVE') or type(relation['publish_person']) is not bool:
        raise ContactWriteError('INVALID_RELATION_PATCH')
    if any(relation[k] is not None and (not isinstance(relation[k],str) or len(relation[k])>255) for k in ('title','role')):
        raise ContactWriteError('INVALID_ROLE_OR_TITLE')
    chosen=relation['public_contact_keys']
    if not isinstance(chosen,list) or any(not isinstance(k,str) for k in chosen) or len(chosen)!=len(set(chosen)):
        raise ContactWriteError('INVALID_PUBLIC_CHANNELS')
    with boundary(ctx['sharing_domain_id']):
        person,_=_person_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        actor_ctx=_actor_context(relation['organization_id'],ctx)
        actor,_=locks.lock_context(actor_ctx,access.Capability.READ_PRIVATE_OVERLAY)
        actor=Organization.objects.only('is_published','sharing_domain_id').get(pk=actor.pk)
        state=_snapshot(person,ctx);rows=_parse_channels(contact_patch,state)
        channels={r.get('key',str(r['id'])):r for r in (state['contacts'] if rows is None else rows)}
        if any(key not in channels for key in chosen):raise ContactWriteError('INVALID_PUBLIC_CHANNELS')
        from crm.services.place_public import preview_person
        row={**relation,'full_name':full_name,**preview_person(person,actor,relation),'selected_contacts':[channels[key] for key in chosen]}
        return {'actor_published':actor.is_published,'people':project_people(actor_published=actor.is_published,rows=[row]),'draft':True}


def _check_editor_patch(patch):
    from . import managed_profiles as profiles
    if (not isinstance(patch, dict) or set(patch) != {"revision", "values", "note_patch", "tag_patch"}
            or not isinstance(patch["values"], dict)
            or set(patch["values"]) - (profiles.CORE_FIELDS["person"] - {"full_name"}) - set(profiles.CLASSIFICATION)):
        raise ContactWriteError("INVALID_PROFILE_PATCH")


def _write_editor_fields(person, ctx, full_name, operation_id, patch, creating):
    """Complete the existing contact transaction. Use the profile writer under the same domain lock."""
    from . import managed_profiles as profiles

    _check_editor_patch(patch)
    profiles.enabled(ctx["sharing_domain_id"])
    revision = patch["revision"]
    if creating:
        if revision is not None:
            raise ContactWriteError("INVALID_REVISION")
        # Links were part of INSERT. Creation and a second canonical core audit
        # for this person in the same transaction are mutually exclusive (0051).
        for key in profiles.CLASSIFICATION:
            if key in patch["values"] and not isinstance(patch["values"][key], list):
                raise ContactWriteError("INVALID_CLASSIFICATION")
        if (not any(patch["values"].get(key) for key in profiles.CLASSIFICATION)
                and patch["tag_patch"] is None and patch["note_patch"] is None):
            return
        revision = profiles._token(profiles._snapshot(person, ctx))
    # The only name input was validated along with the affected public edges.
    profiles._write_profile_locked(
        revision, operation_id, {**patch["values"], "full_name": full_name},
        patch["note_patch"], patch["tag_patch"], False, ctx, completing_contact=True,
    )


def create_contact_person(*, organization_id, operation_id, full_name, contact_patch, relation_patch,
                          confirmed_public, profile_patch=None, expected_public=None, place=None, **ctx):
    """Explicit new person + own assignment + contacts + optional explicit actor edge, one commit."""
    from django.db import models
    from crm.models import PersonTenantAssignment
    operation_id=_operation_id(operation_id)
    if not isinstance(full_name,str) or not full_name.strip() or len(full_name)>255:
        raise ContactWriteError('INVALID_NAME')
    if (organization_id is not None and type(organization_id) is not int) or type(confirmed_public) is not bool:
        raise ContactWriteError('INVALID_CONTEXT')
    if organization_id is not None and place is not None and expected_public is None:
        raise ContactWriteError("STALE_REVISION")
    if organization_id is None:
        if relation_patch != [] or confirmed_public:
            raise ContactWriteError('INVALID_CONTEXT')
    elif not isinstance(relation_patch,list) or len(relation_patch)>100 or not any(isinstance(p,dict) and p.get('organization_id')==organization_id and p.get('action')=='SET' for p in relation_patch):
        raise ContactWriteError('EXPLICIT_ACTOR_RELATION_REQUIRED')
    with boundary(ctx['sharing_domain_id']):
        locks.lock_context(ctx,access.Capability.CREATE_SHARED_PERSON,False)
        if organization_id is not None:
            _authorize_actor(organization_id,ctx)
        if ContactWriteCommit.objects.filter(operation_id=operation_id).exists():raise ContactWriteError('OPERATION_ALREADY_COMMITTED')
        initial = {}
        if profile_patch is not None:
            from . import managed_profiles as profiles
            _check_editor_patch(profile_patch)
            profiles.enabled(ctx["sharing_domain_id"])
            initial = {k: v for k, v in profile_patch["values"].items() if k.endswith("_url")}
            profiles.validate_person_links(initial)
        person=Person(tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],full_name=full_name, **initial)
        models.QuerySet(model=Person).bulk_create([person])
        assignment=PersonTenantAssignment(tenant_id=ctx['tenant_id'],person=person)
        models.QuerySet(model=PersonTenantAssignment).bulk_create([assignment])
        person_ctx={**ctx,'entity_type':'person','entity_id':person.pk,'assignment_id':assignment.pk}
        result=_write_locked(expected_revision=_token(_snapshot(person,person_ctx)),operation_id=operation_id,full_name=full_name,contact_patch=contact_patch,relation_patch=relation_patch,confirmed_public=confirmed_public,created_person=True,profile_patch=profile_patch,expected_public=expected_public,**person_ctx)
        if place is not None:
            from . import managed_actor_creation, places, place_relations
            managed_actor_creation._defer()
            try:
                managed_actor_creation._place(person, person_ctx, place)
            except (places.PlaceError, place_relations.RelationError) as error:
                raise ContactWriteError(str(error)) from None
        return {**result,'person_id':person.pk}


def read_created_person(*, operation_id, **ctx):
    operation_id=_operation_id(operation_id)
    with boundary(ctx['sharing_domain_id']):
        locks.lock_context(ctx,access.Capability.SHARED_MATCH,False)
        receipt=ContactWriteCommit.objects.filter(operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],sharing_domain_id=ctx['sharing_domain_id'],created_person=True).first()
        if receipt is None:return {'committed':False,'current':False,'person_id':None}
        person_ctx={**ctx,'entity_type':'person','entity_id':receipt.person_id,'assignment_id':receipt.assignment_id}
        person,_=_person_context(person_ctx,access.Capability.READ_PRIVATE_OVERLAY)
        current=_token(_snapshot(person,person_ctx))==receipt.after_token
        return {'committed':True,'current':current,'person_id':person.pk}


def preview_new_contact(*, organization_id, full_name, contact_patch, relation, **ctx):
    from crm.services.contact_public import project_people
    keys={'organization_id','title','role','status','publish_person','public_contact_keys'}
    if not isinstance(full_name,str) or not full_name.strip() or len(full_name)>255:
        raise ContactWriteError('INVALID_NAME')
    if not isinstance(relation,dict) or set(relation)!=keys or relation['organization_id']!=organization_id or type(relation['publish_person']) is not bool or relation['status'] not in ('ACTIVE','INACTIVE'):
        raise ContactWriteError('INVALID_RELATION_PATCH')
    if any(relation[k] is not None and (not isinstance(relation[k],str) or len(relation[k])>255) for k in ('title','role')):
        raise ContactWriteError('INVALID_ROLE_OR_TITLE')
    chosen=relation['public_contact_keys']
    if not isinstance(chosen,list) or any(not isinstance(k,str) for k in chosen) or len(set(chosen))!=len(chosen):raise ContactWriteError('INVALID_PUBLIC_CHANNELS')
    with boundary(ctx['sharing_domain_id']):
        actor_ctx=_actor_context(organization_id,ctx)
        actor,_=locks.lock_context(actor_ctx,access.Capability.READ_PRIVATE_OVERLAY)
        actor=Organization.objects.only('is_published','sharing_domain_id').get(pk=actor.pk)
        rows=_parse_channels(contact_patch,{'contacts':[]}) or []
        channels={row['key']:row for row in rows}
        if any(k not in channels for k in chosen):raise ContactWriteError('INVALID_PUBLIC_CHANNELS')
        return {'actor_published':actor.is_published,'people':project_people(actor_published=actor.is_published,rows=[{**relation,'full_name':full_name,'municipality':'',**({'structured_places':[]}if settings.STRUCTURED_PLACE_PUBLIC_ENABLED is True else {}),'selected_contacts':[channels[k] for k in chosen]}]),'draft':True}


def actor_contacts(*, organization_id, **ctx):
    from crm.models import PersonTenantAssignment
    with boundary(ctx['sharing_domain_id']):
        actor_ctx=_actor_context(organization_id,ctx)
        locks.lock_context(actor_ctx,access.Capability.READ_PRIVATE_OVERLAY)
        own=PersonTenantAssignment.objects.filter(tenant_id=ctx['tenant_id'],person__sharing_domain_id=ctx['sharing_domain_id']).values('person_id')
        return list(OrganizationPerson.objects.filter(organization_id=organization_id,sharing_domain_id=ctx['sharing_domain_id'],person_id__in=own).order_by('person__full_name','person_id').values('person_id','person__full_name','title','role','status','publish_person'))
