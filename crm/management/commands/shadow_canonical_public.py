import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from crm.services.canonical_public_shadow import shadow
from crm.services.phone_backfill import write_phone_backfill_manifest


class Command(BaseCommand):
    help = "READ ONLY canonical PUBLIC shadow; private evidence, never an apply/activation plan."
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--scope-path", required=True)
        parser.add_argument("--manifest-path", required=True)
        parser.add_argument("--environment", required=True)
        parser.add_argument("--expected-database", required=True)
        parser.add_argument("--operator-id", required=True, type=int)
        parser.add_argument("--code-baseline", required=True)

    def handle(self, **options):
        try:
            scope = json.loads(Path(options["scope_path"]).read_text())
            report = shadow(scope, **{key: options[key] for key in (
                "environment", "expected_database", "operator_id", "code_baseline",
            )})
            write_phone_backfill_manifest(options["manifest_path"], report)
        except Exception:
            raise CommandError("CANONICAL_PUBLIC_SHADOW_FAILED") from None
        self.stdout.write(json.dumps({
            "state": report["state"], "writes": 0, "summary": report["plan"]["summary"],
            "blocker_codes": report["plan"]["blockers"],
        }, sort_keys=True))
