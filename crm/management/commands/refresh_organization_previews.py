from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Legacy Open Graph refresh is disabled by ADR-013."

    def add_arguments(self, parser):
        parser.add_argument("--tenant-id", type=int, default=None)
        parser.add_argument("--published-only", action="store_true")
        parser.add_argument("--force", action="store_true")

    def handle(self, *args, **options):
        from crm.tenant_access import block_legacy_operator
        block_legacy_operator()
        raise CommandError("Eldre bildeinnhenting er stengt. Bruk bildevalget på aktørkortet.")
