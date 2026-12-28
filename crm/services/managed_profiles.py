"""Managed core + own notes + typed tags in one atomic, freshly authorized save.

No legacy note fallback. Empty overlay, SQL NULL and durable deletion differ.
Only the existing explicit authority/gates can connect the HTTP/Editor journey.
"""
from django.conf import settings
from django.db import connection
from django.db.models import Prefetch
from django.utils import timezone
from crm.models import (Organization, Person, OrganizationNoteOverlay, PersonNoteOverlay,
    CanonicalWriteAudit, PrivateNoteAudit, ManagedProfileCommit, SharingDomainAuthority, InternalTag,
    SharedOrganizationTag, SharedPersonTag)
from crm.services import canonical_writer as core, shared_editorial_tags as tags, sharing_access as access
from crm.services.domain_backfill import _hash


class ManagedProfileError(Exception): pass
CORE_FIELDS={'organization':frozenset({'name','description','email','is_published','org_number','website_url',
    'phone','phone_normalization_region','publish_phone','facebook_url','instagram_url','linkedin_url','tiktok_url','youtube_url'}),'person':frozenset({'full_name','website_url',
    'facebook_url','instagram_url','linkedin_url','tiktok_url','youtube_url'})}
OVERLAYS={'organization':OrganizationNoteOverlay,'person':PersonNoteOverlay}


def enabled(domain):
    for name in ('STRICT_TENANT_ACCESS_ENABLED','SHARING_ACCESS_ENABLED','CANONICAL_WRITER_ENABLED','TENANT_NOTE_OVERLAYS_ENABLED','SHARED_EDITORIAL_TAGS_ENABLED'):
        if getattr(settings,name) is not True: raise ManagedProfileError('MANAGED_PROFILE_DISABLED')
    if not SharingDomainAuthority.objects.filter(sharing_domain_id=domain).exists():raise ManagedProfileError('AUTHORITY_REQUIRED')


def note_state(ctx):
    row=OVERLAYS[ctx['entity_type']].objects.filter(assignment_id=ctx['assignment_id']).values('note','revision','is_deleted').first()
    if row is None:return {'state':'absent','value':None,'revision':0}
    return {'state':'deleted' if row['is_deleted'] else 'null' if row['note'] is None else 'text',
        'value':row['note'],'revision':row['revision']}


CLASSIFICATION = {"category_ids": "categories", "subcategory_ids": "subcategories"}


def _classification(entity):
    return {key: list(getattr(entity, name).order_by("id").values_list("id", flat=True))
            for key, name in CLASSIFICATION.items()}


def _classify(values, state, ctx, confirmed):
    from crm.models import Category, Subcategory
    target = {}
    baseline = {}
    for key in CLASSIFICATION:
        current = state["core"][key]
        ids = values.pop(key, current)
        if (not isinstance(ids, list) or any(type(i) is not int or i < 1 or i >= 2**63 for i in ids)
                or len(set(ids)) != len(ids)):
            raise ManagedProfileError("INVALID_CLASSIFICATION")
        target[key] = sorted(ids)
        baseline[key] = current
    if target == baseline:
        return None, None
    published = state["core"].get("is_published", False)
    capability = access.Capability.EDIT_PUBLISHED_CORE if published else access.Capability.EDIT_SHARED_CORE
    check = access.assess_access(**ctx, capability=capability)
    if not check.allowed:
        raise ManagedProfileError(check.code)
    if (published or values.get("is_published") is True) and confirmed is not True:
        raise core.CanonicalWriteError("GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED")
    cats, subs = target["category_ids"], target["subcategory_ids"]
    if (Category.objects.filter(pk__in=cats).count() != len(cats) or
            Subcategory.objects.filter(pk__in=subs, category_id__in=cats).count() != len(subs)):
        raise ManagedProfileError("INVALID_CLASSIFICATION")
    return target, {"before": baseline, "after": target, "confirmed": confirmed is True}


def validate_person_links(patch):
    from django.core.validators import URLValidator
    from django.core.exceptions import ValidationError
    from urllib.parse import urlsplit
    for field, value in patch.items():
        if not field.endswith("_url") or value in (None, ""):
            continue
        try:
            if not isinstance(value, str) or urlsplit(value).username is not None:
                raise ValueError()
            URLValidator(schemes=["https", "http"])(value)
            Person._meta.get_field(field).clean(value, None)
        except (ValueError, ValidationError):
            raise ManagedProfileError("INVALID_"+field.upper()) from None


def validate_actor_field(key, value):
    from django.core.exceptions import ValidationError
    try:
        if key in ("publish_phone", "is_published"):
            if type(value) is not bool:
                raise ValidationError("boolean")
        elif value is not None and not isinstance(value, str):
            raise ValidationError("type")
        if key == "name" and not (value or "").strip():
            raise ValidationError("empty")
        Organization._meta.get_field(key).clean(value, None)
    except ValidationError:
        field = {"org_number":"ORGANIZATION_NUMBER", "phone_normalization_region":"PHONE",
                 "phone_normalized":"PHONE"}.get(key, key.upper())
        raise ManagedProfileError(f"INVALID_{field}") from None


def _phone(values, current):
    from crm.services.phone_writes import prepare_phone_write, PhoneWriteValidationError
    if not {"phone", "phone_normalization_region"}.intersection(values):
        return
    number = values.get("phone", current["phone"])
    region = values.get("phone_normalization_region", current["phone_normalization_region"])
    if any(v is not None and not isinstance(v, str) for v in (number, region)):
        raise ManagedProfileError("INVALID_PHONE")
    try:
        phone = prepare_phone_write(number, region=region)
    except PhoneWriteValidationError:
        raise ManagedProfileError("INVALID_PHONE") from None
    values.update(phone=phone.raw_value, phone_normalized=phone.normalized_value,
                  phone_normalization_region=phone.normalization_region)


def _snapshot(entity,ctx):
    model=tags.CASES[ctx['entity_type']][0]
    fields = model.objects.filter(pk=entity.pk).values(*sorted(CORE_FIELDS[ctx['entity_type']])).get()
    fields.update(_classification(entity))
    return {'core':fields,
        'canonical_revision':core._revision(ctx['entity_type'],entity.pk,ctx['sharing_domain_id'],{'canonical_write_stamp':entity.canonical_write_stamp}),
        'tags':tags.snapshot(entity,ctx),'note':note_state(ctx)}


def _token(snapshot):
    # Opaque private response only. Never store individual note hashes in audit/Git.
    revision=snapshot['canonical_revision']
    return _hash({**snapshot,'canonical_revision':{'revision':revision.revision,'stamp':str(revision.write_stamp)}})


def read_profile(**ctx):
    enabled(ctx['sharing_domain_id'])
    with tags.boundary():
        entity,_=tags.lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        state=_snapshot(entity,ctx)
        from crm.services import place_relations
        structured={}
        if settings.PLACE_READ_ENABLED is True:
            _,links,field,_=place_relations.CASES[ctx['entity_type']]
            place_relations._lock_places(set(links.objects.filter(**{field:entity.pk}).values_list('place_id',flat=True)))
            structured={'structured_places':place_relations._visible(entity,ctx)}
        if ctx["entity_type"] == "organization":
            from .managed_cards import actor_preview
            structured["preview"] = actor_preview(ctx, entity)
            _, _, link, field = tags.CASES["organization"]
            structured["shared_names"] = list(link.objects.filter(
                **{field:entity.pk}, tag__sharing_domain_id=ctx["sharing_domain_id"]
            ).order_by("tag_id").values_list("tag__name", flat=True))
            if settings.CONTACT_WRITER_ENABLED:
                from .actor_contact_form import publication_basis
                structured["publication"] = publication_basis(ctx, entity)
        return {**structured,'core':state['core'],'note':state['note'],'revision':_token(state),
            'shared':list(tags.CASES[ctx['entity_type']][2].objects.filter(**{tags.CASES[ctx['entity_type']][3]:entity.pk}).order_by('tag_id').values_list('tag_id',flat=True)),
            'internal':list(entity.internal_tags.filter(tenant_id=ctx['tenant_id']).order_by('name','pk').values('id','name','slug')),
            'can_write_core':access.assess_access(**ctx,capability=access.Capability.EDIT_PUBLISHED_CORE if getattr(entity,'is_published',False) else access.Capability.EDIT_SHARED_CORE).allowed,
            'can_publish':ctx['entity_type']=='organization' and access.assess_access(**ctx,capability=access.Capability.PUBLISH).allowed,
            'can_write_private':access.assess_access(**ctx,capability=access.Capability.WRITE_PRIVATE_OVERLAY).allowed}


def _write_note(ctx,decision,patch,operation_id):
    if not isinstance(patch,dict) or set(patch) not in ({'action','value'},{'action'}):raise ManagedProfileError('INVALID_NOTE_PATCH')
    action=patch.get('action')
    if action=='set' and set(patch)=={'action','value'} and (patch['value'] is None or isinstance(patch['value'],str)):
        value=patch['value'];deleted=False;event='set_null' if value is None else 'set_text'
    elif action=='delete' and set(patch)=={'action'}:value=None;deleted=True;event='delete'
    else:raise ManagedProfileError('INVALID_NOTE_PATCH')
    fresh=access.assess_access(**ctx,capability=access.Capability.WRITE_PRIVATE_OVERLAY)
    if not fresh.allowed:raise ManagedProfileError(fresh.code)
    model=OVERLAYS[ctx['entity_type']];row=model.objects.select_for_update().filter(assignment_id=ctx['assignment_id']).first()
    if row and (row.note,row.is_deleted)==(value,deleted):return False
    if row is None and deleted:return False
    before=row.revision if row else 0
    if row:
        row.note=value;row.is_deleted=deleted;row.revision=before+1;row.save(update_fields=['note','is_deleted','revision','updated_at'])
    else:model.objects.create(assignment_id=ctx['assignment_id'],note=value,is_deleted=deleted,revision=1)
    PrivateNoteAudit.objects.create(operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],assignment_id=ctx['assignment_id'],sharing_domain_id=ctx['sharing_domain_id'],agreement_id=fresh.agreement_id,entity_type=ctx['entity_type'],entity_id=ctx['entity_id'],previous_revision=before,revision=before+1,action=event,occurred_at=timezone.now())
    return True


def write_profile(*, expected_revision, operation_id, values, note_patch=None, tag_patch=None, confirmed_public=False, **ctx):
    enabled(ctx['sharing_domain_id']);operation_id=tags.operation_uuid(operation_id)
    if not isinstance(values,dict) or set(values)-CORE_FIELDS.get(ctx['entity_type'],frozenset())-set(CLASSIFICATION):raise ManagedProfileError('INVALID_FIELDS')
    with tags.boundary():
        return _write_profile_locked(expected_revision, operation_id, values, note_patch, tag_patch, confirmed_public, ctx)


def _write_profile_locked(expected_revision, operation_id, values, note_patch, tag_patch, confirmed_public, ctx, *, import_fields=False, completing_contact=False):
    entity,decision=tags.lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
    if ManagedProfileCommit.objects.filter(operation_id=operation_id).exists():raise ManagedProfileError('OPERATION_ALREADY_COMMITTED')
    state=_snapshot(entity,ctx);before=_token(state)
    published_before=bool(getattr(entity,'is_published',False))
    if not isinstance(expected_revision,str) or before!=expected_revision:raise ManagedProfileError('STALE_REVISION')
    changed=False
    allowed=CORE_FIELDS[ctx['entity_type']]
    classification = delta = None
    values = dict(values)
    if ctx["entity_type"] == "organization":
        if not import_fields:
            if "phone_normalized" in values:
                raise ManagedProfileError("INVALID_FIELDS")
            _phone(values, state["core"])
            classification, delta = _classify(values, state, ctx, confirmed_public)
            changed = bool(delta)
        allowed = allowed | {"phone_normalized"}
    elif not import_fields:
        classification, delta = _classify(values, state, ctx, confirmed_public)
        changed = bool(delta)
    if set(values) - allowed:
        raise ManagedProfileError('INVALID_FIELDS')
    patch={k:v for k,v in values.items() if getattr(entity,k)!=v}
    if ctx["entity_type"] == "person":
        validate_person_links(patch)
    if ctx["entity_type"] == "organization" and not import_fields:
        for key, value in patch.items():
            validate_actor_field(key, value)
        if patch.get("org_number"):
            from crm.services.import_v2.matching import organization_number
            number = organization_number(patch["org_number"]) if isinstance(patch["org_number"], str) else None
            if not number or number == "000000000":
                raise ManagedProfileError("INVALID_ORGANIZATION_NUMBER")
            others = Organization.objects.filter(sharing_domain_id=ctx["sharing_domain_id"]).exclude(pk=entity.pk)
            if any(organization_number(value) == number for value in others.values_list("org_number", flat=True)):
                raise ManagedProfileError("INVALID_DUPLICATE_NUMBER")
            patch["org_number"] = number
    if patch:
        model=tags.CASES[ctx['entity_type']][0]
        capability=access.Capability.EDIT_PUBLISHED_CORE if getattr(entity,'is_published',False) else access.Capability.EDIT_SHARED_CORE
        result=core._patch_locked(model=model,fields=allowed,entity={'canonical_write_stamp':entity.canonical_write_stamp,'is_published':getattr(entity,'is_published',False)},decision=decision,capability=capability,expected_revision=state['canonical_revision'],values=patch,context=ctx,managed=True,operation_id=operation_id,confirmed=confirmed_public)
        entity.canonical_write_stamp=result.write_stamp
        if 'is_published' in patch:entity.is_published=patch['is_published']
        changed=True
    if note_patch is not None:changed=_write_note(ctx,decision,note_patch,operation_id) or changed
    if tag_patch is not None:
        if not isinstance(tag_patch,dict) or set(tag_patch)!={'shared_ids','internal_names'}:raise ManagedProfileError('INVALID_TAG_PATCH')
        if (published_before or getattr(entity,'is_published',False)) and set(tag_patch.get('shared_ids',[]))!=set(state['tags']['shared']) and confirmed_public is not True:
            raise core.CanonicalWriteError('GLOBAL_PUBLIC_EFFECT_CONFIRMATION_REQUIRED')
        # The same domain/entity locks and table fence are already held.
        tag_before=tags._hash(tags.snapshot(entity,ctx))
        try:
            tags._write_profile_tags_locked(expected_revision=tag_before,operation_id=str(operation_id),published_before=published_before,**tag_patch,**ctx)
            changed=True
        except tags.SharedTagError as error:
            if str(error)!='NO_CHANGES':raise
    if not changed and completing_contact:
        # A validated empty profile delta needs no second receipt. The outer
        # contact writer still rejects a completely unchanged aggregate.
        return
    if not changed:raise ManagedProfileError('NO_CHANGES')
    enabled(ctx['sharing_domain_id'])
    final = _snapshot(entity,ctx)
    if classification:
        final["core"].update(classification)
    after = _token(final)
    ManagedProfileCommit.objects.create(classification=delta,operation_id=operation_id,actor_id=ctx['user_id'],tenant_id=ctx['tenant_id'],assignment_id=ctx['assignment_id'],sharing_domain_id=ctx['sharing_domain_id'],agreement_id=decision.agreement_id,entity_type=ctx['entity_type'],entity_id=ctx['entity_id'],before_token=before,after_token=after,occurred_at=timezone.now())
    if classification:
        for key, name in CLASSIFICATION.items():
            getattr(entity, name).set(classification[key])
        if _token(_snapshot(entity, ctx)) != after:
            raise ManagedProfileError("STALE_REVISION")
    # A combined person write checks all deferred constraints once both receipts exist.
    if not completing_contact:
        with connection.cursor() as cursor:cursor.execute('SET CONSTRAINTS ALL IMMEDIATE')
    return {'saved':True,'revision':after,'operation_id':str(operation_id)}


def read_back(*,operation_id,before_revision,**ctx):
    enabled(ctx['sharing_domain_id']);operation_id=tags.operation_uuid(operation_id)
    with tags.boundary():
        entity,_=tags.lock_context(ctx,access.Capability.READ_PRIVATE_OVERLAY)
        query={key:ctx[key] for key in ('actor_id','tenant_id','assignment_id','sharing_domain_id','entity_type','entity_id') if key in ctx}
        query['actor_id']=ctx['user_id'];query['operation_id']=operation_id
        if not isinstance(before_revision,str):raise ManagedProfileError('INVALID_REVISION')
        receipt=ManagedProfileCommit.objects.filter(**query,before_token=before_revision).first()
        current=_token(_snapshot(entity,ctx))
        return {'committed':receipt is not None,'current':receipt is not None and receipt.after_token==current,'revision':current}


def list_profiles(*, entity_type, query='', tag_kind=None, tag_id=None, **ctx):
    """Assigned rows only. Batch reads never select a legacy note/foreign overlay."""
    from crm.models import TenantMembership
    from crm.services.images.projection import prefetch_public_image_projection, project_public_image_catalog
    if entity_type not in tags.CASES:raise ManagedProfileError('INVALID_SCOPE')
    enabled(ctx['sharing_domain_id'])
    with tags.boundary():
        tags.lock_context(ctx,access.Capability.SHARED_MATCH,False)
        if not TenantMembership.objects.filter(user_id=ctx['user_id'],tenant_id=ctx['tenant_id'],is_active=True,role__in=access.CAPABILITY_ROLES[access.Capability.READ_PRIVATE_OVERLAY]).exists():raise ManagedProfileError('CAPABILITY_DENIED')
        model,assignments,link,field=tags.CASES[entity_type]
        own=assignments.objects.filter(tenant_id=ctx['tenant_id'],tenant__sharing_domain_id=ctx['sharing_domain_id'],**{field.replace('_id','__sharing_domain_id'):ctx['sharing_domain_id']})
        if entity_type == "organization":
            from .organization_archive import archived_ids
            own = own.exclude(organization_id__in=archived_ids(ctx['tenant_id']))
        own_rows=list(own.values('id',field));by_entity={r[field]:r['id'] for r in own_rows}
        columns=['id','sharing_domain_id','created_at','updated_at',*CORE_FIELDS[entity_type]]
        if entity_type=='organization':columns.extend(['tenant_id','phone_normalized']) # existing public image identity, never serialized
        queryset=model.objects.filter(pk__in=by_entity,sharing_domain_id=ctx['sharing_domain_id']).only(*columns).order_by('name' if entity_type=='organization' else 'full_name')
        shared=link.objects.filter(tag__sharing_domain_id=ctx['sharing_domain_id']).select_related('tag').order_by('tag__name','tag_id')
        queryset=queryset.prefetch_related(Prefetch('shared'+entity_type+'tag_set',queryset=shared,to_attr='_managed_shared'),Prefetch('internal_tags',queryset=InternalTag.objects.filter(tenant_id=ctx['tenant_id']).order_by('name','pk'),to_attr='_managed_internal'),'categories','subcategories__category')
        if entity_type=='organization' and settings.PUBLIC_IMAGE_API_SCHEMA_ENABLED:queryset=prefetch_public_image_projection(queryset)
        entities=list(queryset)
        overlays={r['assignment_id']:r for r in OVERLAYS[entity_type].objects.filter(assignment_id__in=[r['id'] for r in own_rows]).values('assignment_id','note','revision','is_deleted')}
        images={}
        if entity_type=='organization' and settings.PUBLIC_IMAGE_API_SCHEMA_ENABLED:
            from crm.models import OrganizationImageHome
            home_ids=set()
            if TenantMembership.objects.filter(user_id=ctx['user_id'],tenant_id=ctx['tenant_id'],is_active=True,role__in=access.CAPABILITY_ROLES[access.Capability.READ_IMAGE_HOME]).exists():
                home_ids=set(OrganizationImageHome.objects.filter(assignment_id__in=by_entity.values(),assignment__tenant_id=ctx['tenant_id'],organization__sharing_domain_id=ctx['sharing_domain_id']).values_list('organization_id',flat=True))
            images.update(project_public_image_catalog([e for e in entities if e.pk not in home_ids]))
            images.update(project_public_image_catalog([e for e in entities if e.pk in home_ids],for_editor=True,managed_editor=True,private_tenant_id=ctx['tenant_id']))
        from .managed_cards import details
        cards = details(ctx, entity_type, list(by_entity))
        if entity_type == "organization":
            from crm.models import Tenant
            from .phone_writes import phone_dial_uri, phone_country_calling_code_hint
            default_region = Tenant.objects.values_list("default_phone_region", flat=True).get(pk=ctx["tenant_id"])
        result=[]
        for entity in entities:
            row={name:getattr(entity,name) for name in CORE_FIELDS[entity_type]
                 if entity_type != "person" or name == "full_name"}
            note=overlays.get(by_entity[entity.pk]);note_value=None if not note or note['is_deleted'] else note['note']
            row.update(id=entity.pk,note=note_value,note_state='absent' if note is None else 'deleted' if note['is_deleted'] else 'null' if note['note'] is None else 'text',
                tags=[{'id':l.tag_id,'name':l.tag.name,'slug':l.tag.slug,'kind':'shared_editorial'} for l in entity._managed_shared],
                internal_tags=[{'id':t.pk,'name':t.name,'slug':t.slug,'kind':'internal'} for t in entity._managed_internal],
                categories=[{'id':t.pk,'name':t.name,'slug':t.slug} for t in entity.categories.all()],
                subcategories=[{'id':t.pk,'name':t.name,'slug':t.slug,'category_id':t.category_id} for t in entity.subcategories.all()])
            if entity_type=='organization':row['image']=images[entity.pk].projection.as_dict() if entity.pk in images else None
            if entity_type == 'organization':
                row["phone_country_calling_code_hint"] = phone_country_calling_code_hint(
                    normalization_region=entity.phone_normalization_region, default_region=default_region)
                row['phone_dial_uri'] = phone_dial_uri(entity.phone_normalized)
            row.update(cards.get(entity.pk, {}))
            searchable=[row.get(k) for k in ('name','full_name','description','email','note','place_text','place_search','phone')]+[t['name'] for key in ('tags','internal_tags','categories','subcategories') for t in row[key]]
            searchable.extend(c["value"] for c in row.get("contacts", ()))
            searchable.extend(edge[key] for edge in row.get("relations", ()) for key in ("role", "title", "organization_name"))
            if query and query.casefold() not in ' '.join(str(v or '') for v in searchable).casefold():continue
            if tag_kind is not None:
                key='tags' if tag_kind=='shared_editorial' else 'internal_tags' if tag_kind=='internal' else None
                if key is None:raise ManagedProfileError('INVALID_TAG_KIND')
                if not any(t['id']==tag_id for t in row[key]):continue
            result.append(row)
        return result
