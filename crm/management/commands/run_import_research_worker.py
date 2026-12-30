"""Independent C1 consumer. Do not block analysis or the image worker's heartbeat."""
from time import sleep

from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections

from crm.management.commands.run_import_analysis_worker import validate_runtime
from crm.services.import_v2 import research_automation as worker


class Command(BaseCommand):
    help = "Process the pinned C1 staging trial only."

    def add_arguments(self, parser):
        parser.add_argument("--database-identity", required=True)
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        if not worker.enabled():
            raise CommandError("C1 disabled.")
        while worker.enabled():
            close_old_connections()
            validate_runtime(synthetic=False, staging=True, expected=options["database_identity"])
            processed = worker.run_one()
            if options["once"]:
                return
            if not processed:
                sleep(2)
