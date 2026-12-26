"""Bounded READ ONLY source inventory. The detailed plan is private, never Git.

No mapping is inferred from a global title/public flag. Decisions start unset.
No apply operation is supplied by this module.
"""
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from django.db import connection, transaction
from django.core.management.base import CommandError
from crm.models import Organization, Person, PersonContact, OrganizationPerson
from crm.services.domain_backfill import _hash


def inventory():
    if connection.vendor != "postgresql" or connection.in_atomic_block or not connection.get_autocommit():
        raise CommandError("Standalone PostgreSQL READ ONLY transaction required.")
    with transaction.atomic(durable=True):
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cursor.execute("SET LOCAL statement_timeout='30s'")
            cursor.execute("SET LOCAL lock_timeout='2s'")
        people = list(Person.objects.order_by('pk').values('id', 'tenant_id', 'sharing_domain_id', 'email', 'phone', 'title')[:10001])
        contacts = list(PersonContact.objects.order_by('pk').values('id', 'tenant_id', 'person_id', 'type', 'value', 'normalized_value', 'normalization_region', 'is_primary', 'is_public')[:10001])
        links = list(OrganizationPerson.objects.order_by('pk').values('id', 'tenant_id', 'person_id', 'organization_id', 'status', 'publish_person', 'role', 'title')[:10001])
        actors = list(Organization.objects.order_by('pk').values('id', 'tenant_id', 'sharing_domain_id', 'is_published')[:10001])
        if max(len(people), len(contacts), len(links), len(actors)) > 10000:
            raise CommandError("Inventory bound exceeded; narrow scope before running.")
        source = dict(people=people, contacts=contacts, links=links, actors=actors)
        by_person = {p['id']: [c for c in contacts if c['person_id'] == p['id']] for p in people}
        public_actors = {a['id'] for a in actors if a['is_published']}
        primary = Counter((c['person_id'], c['type']) for c in contacts if c['is_primary'])
        fields = {}
        for kind, field in [('EMAIL', 'email'), ('PHONE', 'phone')]:
            rows = [p for p in people if p[field]]
            fields[field] = {
                'direct_nonempty': len(rows),
                'exact_contact_missing': sum(not any(c['type'] == kind and c['value'] == p[field] for c in by_person[p['id']]) for p in rows),
                'primary_different_or_missing': sum(not any(c['type'] == kind and c['is_primary'] and c['value'] == p[field] for c in by_person[p['id']]) for p in rows),
            }
        public_links = [l for l in links if l['organization_id'] in public_actors and l['status'] == 'ACTIVE' and l['publish_person']]
        summary = {
            'people': len(people), 'contacts': len(contacts), 'links': len(links),
            'primary_conflict_groups': sum(n > 1 for n in primary.values()),
            'direct_fields': fields,
            'people_with_multiple_actors': sum(len({l['organization_id'] for l in links if l['person_id'] == p['id']}) > 1 for p in people),
            'global_titles': sum(bool(p['title']) for p in people),
            'public_person_links': len(public_links),
            'legacy_public_channel_occurrences': sum(sum(c['is_public'] for c in by_person[l['person_id']]) for l in public_links),
            'legacy_public_titles': sum(bool(l['title'] if l['title'] is not None else p['title']) for l in public_links for p in people if p['id'] == l['person_id']),
            'target_mapping_approved': False, 'writes': 0,
        }
        decisions = [{'link_id': l['id'], 'person_id': l['person_id'], 'organization_id': l['organization_id'],
                      'role': None, 'title': None, 'public_contact_ids': None, 'approved': False} for l in links]
        return {'version': 1, 'state': 'INVENTORY_ONLY_NOT_APPROVED',
                'captured_at': datetime.now(timezone.utc).isoformat(), 'source_digest': _hash(source),
                'source': source, 'decisions': decisions, 'summary': summary,
                'required_decisions': ['Resolve direct/contact differences and duplicate groups explicitly.',
                    'Choose role/title independently for each actor/person edge.',
                    'Choose public channels per edge; no automatic global-flag copy.',
                    'Approve exact fresh source digest and publication diff before any apply.']}


def write_private_plan(path, plan):
    path = Path(path)
    if not path.is_absolute():
        raise CommandError('Private plan needs an absolute path outside the repository.')
    repo = Path(__file__).resolve().parents[2]
    if path.resolve().is_relative_to(repo) or not path.parent.is_dir():
        raise CommandError('Private plan must be outside the repository in an existing private directory.')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(plan, stream, indent=2, default=str)

