import json
from django.core.management.base import BaseCommand
from crm.services.contact_inventory import inventory, write_private_plan


class Command(BaseCommand):
    help = 'READ ONLY contact inventory. Detailed private plan outside Git, aggregate stdout only.'

    def add_arguments(self, parser):
        parser.add_argument('--private-output', required=True)

    def handle(self, *args, **options):
        plan = inventory()
        write_private_plan(options['private_output'], plan)
        self.stdout.write(json.dumps(plan['summary'], sort_keys=True))
