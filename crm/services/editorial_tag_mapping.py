"""Operator-only additive tag copy. Plans and receipts contain private IDs.

A pre-schema plan can run on existing runtime code in an isolated READ ONLY
operator process. No API, startup hook, import or legacy writer calls this.
"""
import re
from django.db.models import Q
from django.contrib.auth import get_user_model
from django.core.management.base import CommandError
from django.db import connection, transaction
from crm.models import Tag, Tenant, SharingDomain, Organization, Person
from crm.services.domain_backfill import _hash, _environment, _operator, _require_outer_transaction, IDENTIFIER

VERSION = 1
NEW_TABLES = frozenset('crm_'+name for name in (
    'sharededitorialtag', 'sharedorganizationtag', 'sharedpersontag',
    'legacyeditorialtagmapping', 'editorialtagmappingbatch', 'editorialtagaudit'))
SOURCE_TABLES = ('crm_tag', 'crm_organization_tags', 'crm_person_tags',
    'crm_organization', 'crm_person', 'crm_tenant', 'crm_sharingdomain')
PRIVATE_TABLES = ('crm_internaltag', 'crm_organization_internal_tags', 'crm_person_internal_tags')


def require_context(**ctx):
    _environment(ctx['environment'], ctx['expected_database'])
    _operator(ctx['operator_id'])
    if not re.fullmatch('[0-9a-f]{40}', ctx.get('code_baseline', '')):
        raise CommandError('TAG_MAPPING_CODE_BASELINE')


def approval_scope(value):
    if not isinstance(value, dict) or set(value) != {'approval_reference', 'domain', 'tenants', 'sources'}:
        raise CommandError('TAG_MAPPING_APPROVAL_FORMAT')
    from crm.services.domain_backfill import _mapping
    scope = _mapping({k:value[k] for k in ('domain', 'tenants')})
    if not isinstance(value['approval_reference'], str) or not value['approval_reference'].strip():
        raise CommandError('TAG_MAPPING_APPROVAL_REQUIRED')
    domain = scope['domain']
    if list(SharingDomain.objects.filter(pk=domain['id']).values('id','slug','name')) != [domain]:
        raise CommandError('TAG_MAPPING_DOMAIN_IDENTITY')
    expected = [{**t, 'sharing_domain_id':domain['id']} for t in scope['tenants']]
    actual = list(Tenant.objects.filter(pk__in=[t['id'] for t in scope['tenants']]).order_by('id').values('id','slug','name','sharing_domain_id'))
    if actual != expected: raise CommandError('TAG_MAPPING_TENANT_IDENTITY')
    sources=value['sources']
    if not isinstance(sources,list) or not sources: raise CommandError('TAG_MAPPING_EMPTY_APPROVAL')
    seen=set()
    for s in sources:
        if not isinstance(s,dict) or set(s)!={'id','tenant_id','name','slug','target'}:
            raise CommandError('TAG_MAPPING_SOURCE_FORMAT')
        if type(s['id']) is not int or s['id']<=0 or s['id'] in seen or type(s['tenant_id']) is not int or s['tenant_id'] not in [t['id'] for t in scope['tenants']]:
            raise CommandError('TAG_MAPPING_SOURCE_IDENTITY')
        seen.add(s['id'])
        if (not isinstance(s['name'],str) or not s['name'].strip() or len(s['name'])>64
            or not isinstance(s['slug'],str) or not s['slug'] or len(s['slug'])>80
            or not isinstance(s['target'],str) or not IDENTIFIER.fullmatch(s['target'])):
            raise CommandError('TAG_MAPPING_SOURCE_VALUES')
    # Explicit groups only. Equal names never silently determine grouping.
    groups={}
    for s in sources:
        identity=(s['name'],s['slug'])
        if s['target'] in groups and groups[s['target']]!=identity:
            raise CommandError('TAG_MAPPING_SEMANTIC_MERGE_FORBIDDEN')
        groups[s['target']]=identity
    if len(set(groups.values()))!=len(groups):
        raise CommandError('TAG_MAPPING_DUPLICATE_TARGET_KEY')
    return {**scope,'approval_reference':value['approval_reference'],'sources':sorted(sources,key=lambda s:s['id'])}


def schema_present():
    tables=set(connection.introspection.table_names());present=NEW_TABLES&tables
    if present and present!=NEW_TABLES:raise CommandError('TAG_MAPPING_PARTIAL_SCHEMA')
    return bool(present)


def private_fingerprint():
    result={}
    for table in PRIVATE_TABLES:
        with connection.cursor() as c:
            c.execute(f'SELECT row_to_json(t) FROM "{table}" t ORDER BY id')
            rows=[r[0] for r in c.fetchall()]
        result[table]={'count':len(rows),'digest':_hash(rows)}
    return result


def target_state(domain):
    with connection.cursor() as c:
        c.execute('SELECT id,sharing_domain_id,name,slug FROM crm_sharededitorialtag WHERE sharing_domain_id=%s ORDER BY id',[domain])
        tags=[dict(zip(('id','sharing_domain_id','name','slug'),r)) for r in c.fetchall()]
        links={}
        for label,field in (('organization','organization_id'),('person','person_id')):
            c.execute(f'SELECT l.{field},l.tag_id FROM crm_shared{label}tag l JOIN crm_sharededitorialtag t ON t.id=l.tag_id WHERE t.sharing_domain_id=%s ORDER BY l.{field},l.tag_id',[domain])
            links[label]=[list(r) for r in c.fetchall()]
        c.execute('SELECT m.source_id,m.target_id,m.source_tenant_id,m.source_name,m.source_slug FROM crm_legacyeditorialtagmapping m JOIN crm_sharededitorialtag t ON t.id=m.target_id WHERE t.sharing_domain_id=%s ORDER BY source_id',[domain])
        mappings=[list(r) for r in c.fetchall()]
    return dict(tags=tags,links=links,mappings=mappings)


def _extension(p, batch_id):
    """Append to an exact committed copy before cutover, never repair or replace it."""
    from crm.models import EditorialTagAudit, EditorialTagMappingBatch

    if not p["schema_present"] or not isinstance(batch_id, str) or not IDENTIFIER.fullmatch(batch_id):
        raise CommandError("TAG_MAPPING_EXTENSION_REFERENCE")
    ctx, approved, targets = p["context"], p["approval"], p["targets"]
    domain = approved["domain"]["id"]
    prior = EditorialTagMappingBatch.objects.filter(
        environment=ctx["environment"], database_identity=ctx["expected_database"], batch_id=batch_id,
    ).first()
    if not prior or prior.receipt["plan"]["approval"]["domain"] != approved["domain"]:
        raise CommandError("TAG_MAPPING_EXTENSION_BASE_UNKNOWN")
    old = prior.receipt["plan"]
    if old["digest"] != prior.plan_digest or old["digest"] != _hash({k:v for k,v in old.items() if k != "digest"}):
        raise CommandError("TAG_MAPPING_EXTENSION_BASE_INVALID")

    def block(code):
        p["blockers"].append({"code": code})

    if approved["approval_reference"].strip() == old["approval"]["approval_reference"].strip():
        block("NEW_APPROVAL_REQUIRED")
    if p["excluded_new_sources"]:
        block("UNAPPROVED_DOMAIN_SOURCE")
    if any(t not in approved["tenants"] for t in old["approval"]["tenants"]):
        block("PREVIOUS_TENANT_SCOPE_CHANGED")
    if targets != prior.receipt["targets"]:
        block("PREVIOUS_TARGETS_CHANGED")
    if EditorialTagAudit.objects.filter(sharing_domain_id=domain).exists():
        block("SHARED_WRITES_PRESENT")

    sources = {s["id"]: s for s in approved["sources"]}
    previous = {s["id"]: s for s in old["approval"]["sources"]}
    if any(sources.get(key) != source for key,source in previous.items()):
        block("PREVIOUS_APPROVAL_CHANGED")
    mapped = {source: target for source,target,*_ in targets["mappings"]}
    concepts = {t["id"]: (t["name"], t["slug"]) for t in targets["tags"]}
    if set(mapped) != set(previous) or set(mapped.values()) != set(concepts) or any(
        concepts.get(mapped.get(key)) != (s["name"], s["slug"]) for key,s in previous.items()
    ):
        block("PREVIOUS_MAPPING_INCOMPLETE")
    desired = {s["target"]: (s["name"], s["slug"]) for s in sources.values()}
    if any(len({pair[index] for pair in desired.values()}) != len(desired) for index in (0, 1)):
        block("TARGET_IDENTITY_CONFLICT")

    missing = {}
    for label,model in (("organization", Organization), ("person", Person)):
        own = Q(**{label+"__sharing_domain_id":domain}) | Q(**{label+"__tenant__sharing_domain_id":domain})
        if model.tags.through.objects.filter(own).exclude(tag_id__in=list(sources)).exists():
            block("UNAPPROVED_PROFILE_LINK")
        current = {tuple(row) for row in p["links"][label]}
        if not all(tuple(row) in current for row in old["links"][label]):
            block("PREVIOUS_SOURCE_LINK_MISSING")
        expected = {(key, mapped[source]) for key,source,_,_ in current if source in mapped}
        actual = {tuple(row) for row in targets["links"][label]}
        if actual - expected:
            block("EXTRA_TARGET_LINK")
        missing[label] = [[key,source] for key,source,_,_ in p["links"][label]
                          if (key, mapped.get(source)) not in actual]

    unmapped = sorted(set(sources) - set(mapped))
    if not unmapped and not any(missing.values()):
        block("NO_ADDITIONS")
    p["extension"] = {"batch_id":batch_id, "base_digest":prior.plan_digest,
                      "new_sources":unmapped, "missing_links":missing}
    p["summary"].update(new_sources=len(unmapped), new_concepts=len(set(desired.values()) - set(concepts.values())),
                        new_actor_links=len(missing["organization"]), new_person_links=len(missing["person"]))


def plan(approval,ctx, *, extend_batch=None):
    approved=approval_scope(approval);require_context(**ctx)
    domain=approved['domain']['id'];sources=approved['sources'];ids=[s['id'] for s in sources]
    current=list(Tag.objects.filter(pk__in=ids).order_by('pk').values('id','tenant_id','name','slug'))
    expected=[{k:s[k] for k in ('id','tenant_id','name','slug')} for s in sources]
    blockers=[];by_id={r['id']:r for r in current}
    for s in expected:
        if by_id.get(s['id'])!=s: blockers.append({'code':'SOURCE_MISSING_OR_CHANGED','source_id':s['id']})
    extras=list(Tag.objects.filter(tenant__sharing_domain_id=domain).exclude(pk__in=ids).order_by('pk').values('id','tenant_id','name','slug'))
    links={}
    for label,field in (('organization','organization_id'),('person','person_id')):
        with connection.cursor() as c:
            c.execute(f'''SELECT l.{field},l.tag_id,p.tenant_id,p.sharing_domain_id
                FROM crm_{label}_tags l LEFT JOIN crm_{label} p ON p.id=l.{field}
                WHERE l.tag_id=ANY(%s) ORDER BY l.{field},l.tag_id''',[ids])
            rows=[list(r) for r in c.fetchall()]
        links[label]=rows
        for pk,tag,tenant,bound in rows:
            if tenant!=by_id.get(tag,{}).get('tenant_id') or bound!=domain:
                blockers.append({'code':'PROFILE_TAG_SCOPE','model':label,'profile_id':pk,'source_id':tag})
    present=schema_present()
    targets=target_state(domain) if present else {'tags':[],'links':{'organization':[],'person':[]},'mappings':[]}
    if extend_batch is None and any(m[0] in ids for m in targets['mappings']): blockers.append({'code':'SOURCE_ALREADY_MAPPED_USE_READ_BACK'})
    for s in sources:
        for t in targets['tags']:
            if (t['name']==s['name'] or t['slug']==s['slug']) and (t['name'],t['slug'])!=(s['name'],s['slug']):
                blockers.append({'code':'TARGET_IDENTITY_CONFLICT','source_id':s['id']})
    result={'version':VERSION,'approval':approved,'context':ctx,'source_rows':current,'links':links,
        'excluded_new_sources':extras,'schema_present':present,'targets':targets,'private':private_fingerprint(),
        'blockers':blockers,'summary':{'approved_sources':len(sources),'target_concepts':len({s['target'] for s in sources}),
            'actor_links':len(links['organization']),'person_links':len(links['person']),
            'excluded_new_sources':len(extras),'changed_or_missing_sources':sum(by_id.get(s['id'])!=s for s in expected)}}
    if extend_batch is not None:
        _extension(result, extend_batch)
    result['digest']=_hash(result);return result


def boundary(read_only):
    # Keep transaction ownership explicit for timeout/COMMIT semantics.
    _require_outer_transaction()
    if not connection.get_autocommit():raise CommandError('TAG_MAPPING_AUTOCOMMIT_REQUIRED')
    return transaction.atomic(durable=True)


def setup(read_only):
    with connection.cursor() as c:
        c.execute('SET TRANSACTION ISOLATION LEVEL '+('REPEATABLE READ READ ONLY' if read_only else 'READ COMMITTED'))
        c.execute("SET LOCAL lock_timeout='5s'");c.execute("SET LOCAL statement_timeout='30s'")


def dry_run(approval,*,extend_batch=None,**ctx):
    with boundary(True):
        setup(True);p=plan(approval,ctx,extend_batch=extend_batch)
    return {'mode':'DRY_RUN','state':'BLOCKED' if p['blockers'] else 'READY' if p['schema_present'] else 'READY_PENDING_SCHEMA','writes':0,'plan':p}


def read_batch(*,environment,expected_database,operator_id,batch_id):
    with boundary(True):
        setup(True);_environment(environment,expected_database);_operator(operator_id)
        if not schema_present():raise CommandError('TAG_MAPPING_SCHEMA_REQUIRED')
        from crm.models import EditorialTagMappingBatch
        b=EditorialTagMappingBatch.objects.filter(environment=environment,database_identity=expected_database,batch_id=batch_id).first()
        if b is None:raise CommandError('TAG_MAPPING_BATCH_UNKNOWN_REPLAN')
        p=b.receipt['plan'];ctx=p['context'];current=plan(p['approval'],ctx)
        expected=b.receipt['targets'];now=target_state(p['approval']['domain']['id'])
        return {'mode':'READ_BACK','state':'COMMITTED_VERIFIED','batch_id':batch_id,
            'source_matches':all(current[k]==p[k] for k in ('source_rows','links','excluded_new_sources','private')),
            'targets_match':now==expected,'receipt':b.receipt}


def apply_mapping(*,approval,expected_digest,batch_id,extend_batch=None,**ctx):
    if not isinstance(batch_id,str) or not IDENTIFIER.fullmatch(batch_id) or not re.fullmatch('[0-9a-f]{64}',expected_digest or ''):
        raise CommandError('TAG_MAPPING_REQUEST_IDENTITY')
    request={'approval':approval,'context':ctx,'expected_digest':expected_digest}
    if extend_batch is not None:
        request['extend_batch']=extend_batch
    request_digest=_hash(request)
    result=None
    try:
        with boundary(False):
            setup(False);require_context(**ctx)
            if not schema_present():raise CommandError('TAG_MAPPING_SCHEMA_REQUIRED')
            # Global sorted order also freezes legacy M2M writes, which do not
            # participate in profile row revision locking.
            with connection.cursor() as c:
                for table in sorted(NEW_TABLES|set(PRIVATE_TABLES)|{'crm_tag','crm_organization_tags','crm_person_tags'}) + sorted(set(SOURCE_TABLES)-{'crm_tag','crm_organization_tags','crm_person_tags'}|{get_user_model()._meta.db_table}):
                    c.execute(f'LOCK TABLE "{table}" IN SHARE ROW EXCLUSIVE MODE')
                if extend_batch is not None:
                    c.execute('LOCK TABLE crm_sharingdomainauthority IN SHARE ROW EXCLUSIVE MODE')
            from crm.models import (EditorialTagMappingBatch,SharedEditorialTag,SharedOrganizationTag,SharedPersonTag,LegacyEditorialTagMapping)
            key=dict(environment=ctx['environment'],database_identity=ctx['expected_database'],batch_id=batch_id)
            existing=EditorialTagMappingBatch.objects.filter(**key).first()
            if existing:
                if existing.request_digest!=request_digest:raise CommandError('TAG_MAPPING_BATCH_REQUEST_CONFLICT')
                result=True
            else:
                p=plan(approval,ctx,extend_batch=extend_batch)
                if p['digest']!=expected_digest:raise CommandError('TAG_MAPPING_STALE_PLAN')
                if p['blockers']:raise CommandError('TAG_MAPPING_BLOCKED_PLAN')
                domain = p['approval']['domain']['id']
                extension = p.get('extension')
                by_source = {source:target for source,target,*_ in p['targets']['mappings']}
                targets = {}
                pending = [s for s in p['approval']['sources'] if s['id'] not in by_source]
                for s in pending:
                    if s['target'] not in targets:
                        targets[s['target']],_=SharedEditorialTag.objects.get_or_create(
                            sharing_domain_id=domain,name=s['name'],slug=s['slug'])
                    by_source[s['id']]=targets[s['target']].pk
                for label,model,field in (('organization',SharedOrganizationTag,'organization_id'),('person',SharedPersonTag,'person_id')):
                    links = extension['missing_links'][label] if extension else p['links'][label]
                    for pk,source,*_ in links:
                        model.objects.get_or_create(**{field:pk,'tag_id':by_source[source]})
                # Build immutable receipt before its FK-dependent provenance rows.
                state=target_state(domain)
                state['mappings']=sorted(state['mappings']+[[s['id'],by_source[s['id']],s['tenant_id'],s['name'],s['slug']] for s in pending])
                receipt={'plan':p,'targets':state}
                batch=EditorialTagMappingBatch.objects.create(**key,request_digest=request_digest,plan_digest=expected_digest,
                    operator_id=ctx['operator_id'],code_baseline=ctx['code_baseline'],receipt=receipt)
                for s in pending:
                    LegacyEditorialTagMapping.objects.create(source_id=s['id'],target_id=by_source[s['id']],batch=batch,
                        source_tenant_id=s['tenant_id'],source_name=s['name'],source_slug=s['slug'])
                if extension:
                    with connection.cursor() as cursor:
                        cursor.execute('SELECT crm_tag_cutover_ready(%s)', [domain])
                        if cursor.fetchone()[0] is not True:
                            raise CommandError('TAG_MAPPING_EXTENSION_INCOMPLETE')
                after=plan(approval,ctx)
                if any(after[k]!=p[k] for k in ('source_rows','links','excluded_new_sources','private')) or target_state(p['approval']['domain']['id'])!=state:
                    raise CommandError('TAG_MAPPING_POSTCONDITION')
    except CommandError:raise
    except Exception:raise CommandError('TAG_MAPPING_OUTCOME_REQUIRES_READ_BACK') from None
    # A lost response is resolved from committed evidence, never blind copying.
    return read_batch(environment=ctx['environment'],expected_database=ctx['expected_database'],operator_id=ctx['operator_id'],batch_id=batch_id)


def public_report(report):
    result={k:report[k] for k in ('mode','state','writes','batch_id','source_matches','targets_match') if k in report}
    if 'plan' in report:
        p=report['plan'];result.update(plan_digest=p['digest'],summary=p['summary'],blocker_codes=sorted({b['code'] for b in p['blockers']}))
    return result
