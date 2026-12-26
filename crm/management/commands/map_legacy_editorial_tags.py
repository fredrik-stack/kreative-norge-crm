import json
from pathlib import Path
from django.core.management.base import BaseCommand,CommandError
from crm.services.editorial_tag_mapping import dry_run,apply_mapping,read_batch,public_report
from crm.services.phone_backfill import write_phone_backfill_manifest

class Command(BaseCommand):
    help='Explicit approved Tag mapping; default is READ ONLY. Private manifests stay outside Git.'
    requires_system_checks=[]
    def create_parser(self,*args,**kwargs):
        p=super().create_parser(*args,**kwargs);p.allow_abbrev=False;return p
    def add_arguments(self,p):
        for name in ('environment','expected-database','operator-id'):
            p.add_argument('--'+name,required=True,type=int if name=='operator-id' else str)
        p.add_argument('--approval');p.add_argument('--code-baseline');p.add_argument('--plan-path');p.add_argument('--receipt-path')
        p.add_argument('--extend-batch',help='Require exact earlier batch and a complete new approval. Add only missing mappings and links.')
        p.add_argument('--batch-id');p.add_argument('--expected-digest')
        mode=p.add_mutually_exclusive_group();mode.add_argument('--apply',action='store_true');mode.add_argument('--read-batch',action='store_true')
    def handle(self,**opts):
        try:
            ctx={k:opts[k] for k in ('environment','expected_database','operator_id')}
            if opts['read_batch']:
                if opts['extend_batch'] is not None or any(opts[k] for k in ('approval','code_baseline','plan_path','expected_digest')):raise CommandError('TAG_MAPPING_READ_ARGUMENTS')
                report=read_batch(**ctx,batch_id=opts['batch_id'])
            else:
                if not opts['approval']:raise CommandError('TAG_MAPPING_APPROVAL_REQUIRED')
                approval=json.loads(Path(opts['approval']).read_text());ctx['code_baseline']=opts['code_baseline']
                if opts['apply']:
                    if opts['plan_path'] or not opts['receipt_path']:raise CommandError('TAG_MAPPING_APPLY_RECEIPT_REQUIRED')
                    # Validate no-clobber receipt destination BEFORE a possible commit.
                    from crm.services.phone_backfill import _validate_manifest_parent
                    path=_validate_manifest_parent(Path(opts['receipt_path']))
                    if path.exists() or path.is_symlink():raise CommandError('TAG_MAPPING_RECEIPT_EXISTS')
                    report=apply_mapping(approval=approval,extend_batch=opts['extend_batch'],expected_digest=opts['expected_digest'],batch_id=opts['batch_id'],**ctx)
                else:
                    if not opts['plan_path'] or any(opts[k] for k in ('receipt_path','batch_id','expected_digest')):raise CommandError('TAG_MAPPING_PLAN_ARGUMENTS')
                    report=dry_run(approval,extend_batch=opts['extend_batch'],**ctx);write_phone_backfill_manifest(opts['plan_path'],report)
            if opts['receipt_path']:write_phone_backfill_manifest(opts['receipt_path'],report)
        except Exception as error:
            code=str(error) if isinstance(error,CommandError) and str(error).startswith('TAG_MAPPING_') else 'TAG_MAPPING_FAILED_USE_READ_BACK'
            raise CommandError(code) from None
        self.stdout.write(json.dumps(public_report(report),sort_keys=True))
