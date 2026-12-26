"""Daily operator job. Never available as a web, worker or admin action."""
import json
from hashlib import sha256
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError
from crm.management.commands.run_import_analysis_worker import validate_runtime
from crm.services.domain_backfill import database_identity
from crm.services.import_v2 import retention, storage


class Command(BaseCommand):
    help = "Report aggregate retention status or maintain the selected private import store."

    def add_arguments(self,parser):
        parser.add_argument('mode', choices=('check','notify','apply','recover','restore'))
        parser.add_argument('--database-identity',required=True)
        parser.add_argument('--history',type=Path,required=True)
        parser.add_argument('--history-digest')
        parser.add_argument('--selection-digest')
        parser.add_argument('--synthetic',action='store_true')

    def handle(self,*args,**opts):
        mode,expected,folder = opts['mode'],opts['database_identity'],opts['history']
        if expected != database_identity():
            raise CommandError('DATABASE_IDENTITY_MISMATCH')
        try:
            if mode=='restore':
                digest = retention.reconcile(folder,restore=True,expected_digest=opts['history_digest'])
                self.stdout.write(json.dumps(dict(restored=True,history_digest=digest)))
                return
            synthetic=opts['synthetic']
            validate_runtime(synthetic=synthetic,staging=not synthetic,expected=expected)
            if synthetic and not expected.split(':')[-1].startswith(('kn_dec_','test_')):
                raise CommandError('REQUIRES_LOCAL_TEST_DATABASE')
            if not synthetic and folder!=Path('/run/kn-import-history'):
                raise CommandError('REQUIRES_OPERATOR_HISTORY')
            if mode=='recover':
                digest=retention.reconcile(folder)
            else:
                digest=retention.history_digest(folder)
            if mode in ('notify','apply') and digest!=opts['history_digest']:
                raise CommandError('INDEPENDENT_HISTORY_MISMATCH')
            notified=retention.notify() if mode in ('notify','apply') else 0
            due=retention.expired_ids()
            from crm.models import ImportJob
            references=sorted(str(pk) for pk in ImportJob.objects.filter(
                pk__in=due).values_list('v2_draft__source_id',flat=True))
            selection=sha256(json.dumps(references,separators=(',',':')).encode()).hexdigest()
            if mode=='apply' and opts['selection_digest']!=selection:
                raise CommandError('DUE_SET_CHANGED')
            erased=0
            if mode=='notify':
                digest=retention.reconcile(folder)
            if mode=='apply':
                retention.reconcile(folder)
                for pk in due:
                    if database_identity()!=expected:
                        raise CommandError('DATABASE_IDENTITY_MISMATCH')
                    retention.erase(pk,folder)
                    erased+=1
                digest=retention.reconcile(folder)
            self.stdout.write(json.dumps(dict(references=references if mode=="check" else [],notified=notified,expired=len(due),erased=erased,history_digest=digest)))
        except (DatabaseError,OSError,ValueError,KeyError,retention.RetentionError,storage.StorageError):
            raise CommandError('RETENTION_STOPPED_VERIFY_PRIVATE_HISTORY_AND_COMMIT') from None
