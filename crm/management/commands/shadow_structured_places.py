import json
from django.core.management.base import BaseCommand
from crm.services.place_shadow import shadow
from crm.services.contact_inventory import write_private_plan

class Command(BaseCommand):
    help='READ ONLY grouped legacy/structured-place shadow. No profile identifiers or apply path.'
    def add_arguments(self,parser):parser.add_argument('--private-output',required=True)
    def handle(self,*args,**options):
        result=shadow();write_private_plan(options['private_output'],result)
        self.stdout.write(json.dumps({'state':result['state'],'writes':0,'mapping_approved':False,'profile_identifiers_exported':0,**result['summary']},sort_keys=True))
