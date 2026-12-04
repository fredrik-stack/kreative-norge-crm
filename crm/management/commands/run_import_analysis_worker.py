import signal
from threading import Event
from time import monotonic

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, close_old_connections

from crm.services.domain_backfill import database_identity
from crm.services.import_v2 import analysis, jobs


class Command(BaseCommand):
    help = "Run isolated Import 2.0 analysis tasks using the PostgreSQL work table."

    def add_arguments(self, parser):
        parser.add_argument("--synthetic", action="store_true", required=True)
        parser.add_argument("--database-identity", required=True)
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        try:
            analysis.enabled()
        except jobs.DraftError:
            raise CommandError("Import analysis is disabled.") from None
        if not options["synthetic"] or database_identity() != options["database_identity"]:
            raise CommandError("The worker requires the explicitly selected synthetic database.")
        stop = Event()

        def request_stop(*_args):
            stop.set()

        previous = {sig: signal.signal(sig, request_stop) for sig in (signal.SIGTERM, signal.SIGINT)}
        last_sweep = 0.0
        try:
            while not stop.is_set():
                if monotonic() - last_sweep >= 60:
                    from crm.services.import_v2.transient_image import sweep
                    sweep()
                    last_sweep = monotonic()
                close_old_connections()
                try:
                    if database_identity() != options["database_identity"]:
                        raise CommandError("The database identity changed.")
                    processed = analysis.run_one()
                except (DatabaseError, jobs.DraftError):
                    self.stderr.write("IMPORT_ANALYSIS_RECHECK_DATABASE")
                    if options["once"]:
                        raise CommandError("Check persisted analysis state before retrying.") from None
                    processed = False
                if options["once"]:
                    return
                if not processed:
                    stop.wait(0.25)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
