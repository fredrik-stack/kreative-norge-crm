import os
import signal
from threading import Event
from time import monotonic

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, close_old_connections

from crm.services.domain_backfill import database_identity
from crm.services.import_v2 import analysis, jobs, model_trial, transient_image


def validate_runtime(*, synthetic, staging, expected):
    if synthetic == staging or not expected or database_identity() != expected:
        raise CommandError("The worker requires an explicit matching database and environment.")
    if synthetic:
        if (settings.IMPORT_WORKER_ENVIRONMENT not in ("", "synthetic")
                or settings.IMPORT_WORKER_DATABASE_IDENTITY
                or settings.PUBLIC_SITE_ORIGIN == "https://staging.northernsound.no"):
            raise CommandError("Synthetic execution is unavailable in the deployed environment.")
        return
    if (settings.IMPORT_WORKER_ENVIRONMENT != "staging" or settings.DEBUG
            or settings.PUBLIC_SITE_ORIGIN != "https://staging.northernsound.no"
            or settings.IMPORT_WORKER_DATABASE_IDENTITY != expected):
        raise CommandError("Staging worker configuration mismatch.")
    try:
        transient_image.root()
    except transient_image.ImagePreparationError:
        raise CommandError("Private transient storage unavailable.") from None


class Command(BaseCommand):
    help = "Run Import 2.0 analysis tasks against one explicitly pinned PostgreSQL database."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group(required=True)
        mode.add_argument("--synthetic", action="store_true")
        mode.add_argument("--staging", action="store_true")
        parser.add_argument("--database-identity", required=True)
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        try:
            analysis.enabled()
        except jobs.DraftError:
            raise CommandError("Import analysis is disabled.") from None
        expected = options["database_identity"]
        staging = options["staging"]
        validate_runtime(synthetic=options["synthetic"], staging=staging, expected=expected)
        if staging:
            # Container PID 1 is reused on restart. A previous healthy loop
            # must never certify this worker before its first successful poll.
            (transient_image.root() / (".worker-" + str(os.getpid()))).unlink(missing_ok=True)
        stop = Event()

        def request_stop(*_args):
            stop.set()

        previous = {sig: signal.signal(sig, request_stop) for sig in (signal.SIGTERM, signal.SIGINT)}
        last_sweep = last_heartbeat = float("-inf")
        failures = 0
        try:
            while not stop.is_set():
                if monotonic() - last_sweep >= 60:
                    transient_image.sweep()
                    last_sweep = monotonic()
                close_old_connections()
                try:
                    if database_identity() != expected:
                        raise CommandError("The database identity changed.")
                    if staging and monotonic() - last_heartbeat >= 10:
                        heartbeat = transient_image.root() / (".worker-" + str(os.getpid()))
                    else:
                        heartbeat = None
                    if staging and heartbeat:
                        model_trial.sweep()
                    processed = (staging and model_trial.run_one()) or analysis.run_one()
                    failures = 0
                    if heartbeat:
                        heartbeat.touch(mode=0o600)
                        last_heartbeat = monotonic()
                except (DatabaseError, jobs.DraftError):
                    self.stderr.write("IMPORT_ANALYSIS_RECHECK_DATABASE")
                    failures += 1
                    if options["once"] or failures >= 5:
                        raise CommandError("Check persisted analysis state before retrying.") from None
                    processed = False
                if options["once"]:
                    return
                if not processed:
                    stop.wait(0.25 if not failures else 2)
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
