"""Permit typed person creation only with one atomic contact receipt; inactive."""
import importlib
from django.db import migrations

previous=importlib.import_module('crm.migrations.0046_image_home_and_assignments')

def function(source,name):
    start=source.index('CREATE '+('OR REPLACE ' if 'CREATE OR REPLACE FUNCTION '+name in source else '')+'FUNCTION '+name+'()')
    return source[start:].split('END $$;',1)[0]+'END $$;'

old_legacy=function(previous.FORWARD_SQL,'crm_legacy_authority_guard')
new_legacy=old_legacy.replace(" IF TG_TABLE_NAME='crm_organization' AND TG_OP='INSERT'", " IF TG_TABLE_NAME='crm_person' AND TG_OP='INSERT' AND EXISTS(SELECT 1 FROM crm_contactdomainauthority WHERE sharing_domain_id=d) THEN RETURN NEW; END IF;\n IF TG_TABLE_NAME='crm_organization' AND TG_OP='INSERT'")
old_assignment=function(previous.FORWARD_SQL,'crm_assignment_managed_guard').replace('CREATE FUNCTION','CREATE OR REPLACE FUNCTION',1)
new_assignment=old_assignment.replace(" IF NOT EXISTS(SELECT 1 FROM crm_canonicalassignmentaudit", " IF kind='person' AND EXISTS(SELECT 1 FROM crm_contactwritecommit c WHERE c.transaction_id=txid_current() AND c.created_person AND c.sharing_domain_id=domain AND c.person_id=entity AND c.assignment_id=NEW.id AND c.tenant_id=NEW.tenant_id) THEN RETURN NULL; END IF;\n IF NOT EXISTS(SELECT 1 FROM crm_canonicalassignmentaudit")
assert new_assignment!=old_assignment and new_legacy!=old_legacy

FORWARD=new_legacy+new_assignment+r'''
CREATE FUNCTION crm_contact_person_created() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE d bigint;
BEGIN
 SELECT sharing_domain_id INTO d FROM crm_tenant WHERE id=NEW.tenant_id;
 IF NOT EXISTS(SELECT 1 FROM crm_contactdomainauthority WHERE sharing_domain_id=d) THEN RETURN NULL; END IF;
 IF NEW.sharing_domain_id IS DISTINCT FROM d OR NEW.title IS NOT NULL OR NEW.email IS NOT NULL OR NEW.phone IS NOT NULL OR NEW.note IS NOT NULL
  OR NOT EXISTS(SELECT 1 FROM crm_contactwritecommit c JOIN crm_persontenantassignment a ON a.id=c.assignment_id WHERE c.transaction_id=txid_current() AND c.created_person AND c.person_id=NEW.id AND c.sharing_domain_id=d AND c.tenant_id=NEW.tenant_id AND a.person_id=NEW.id AND a.tenant_id=NEW.tenant_id AND a.xmin::text::bigint=(txid_current()%4294967296)) THEN
  RAISE EXCEPTION 'New canonical person requires atomic private contact creation' USING ERRCODE='23514';
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER contact_person_created AFTER INSERT ON crm_person DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION crm_contact_person_created();
CREATE FUNCTION crm_contact_creation_receipt() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.created_person AND (
  NOT EXISTS(SELECT 1 FROM crm_person p JOIN crm_persontenantassignment a ON a.id=NEW.assignment_id
   WHERE p.id=NEW.person_id AND p.tenant_id=NEW.tenant_id AND p.sharing_domain_id=NEW.sharing_domain_id
   AND a.person_id=p.id AND a.tenant_id=NEW.tenant_id
   AND p.xmin::text::bigint=(txid_current()%4294967296) AND a.xmin::text::bigint=(txid_current()%4294967296))
  OR EXISTS(SELECT 1 FROM crm_canonicalwriteaudit a WHERE a.transaction_id=txid_current() AND a.entity_type='person' AND a.entity_id=NEW.person_id)
 ) THEN
  RAISE EXCEPTION 'Creation receipt requires new person in exact transaction' USING ERRCODE='23514';
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER contact_creation_receipt AFTER INSERT ON crm_contactwritecommit DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION crm_contact_creation_receipt();
'''
REVERSE='''DROP TRIGGER contact_creation_receipt ON crm_contactwritecommit;
DROP FUNCTION crm_contact_creation_receipt();
DROP TRIGGER contact_person_created ON crm_person;
DROP FUNCTION crm_contact_person_created();
'''+old_legacy+old_assignment


def require_unused(apps,schema_editor):
    with schema_editor.connection.cursor() as c:
        c.execute('SHOW transaction_isolation')
        if c.fetchone()[0]!='read committed':raise RuntimeError('Creation reverse requires READ COMMITTED.')
        c.execute("SET LOCAL lock_timeout='2s'")
        c.execute('LOCK TABLE crm_contactwritecommit IN ACCESS EXCLUSIVE MODE')
        c.execute('SELECT EXISTS(SELECT 1 FROM crm_contactwritecommit WHERE created_person)')
        if c.fetchone()[0]:raise RuntimeError('Person creation history requires code-only rollback.')

class Migration(migrations.Migration):
    dependencies=[('crm','0050_atomic_contact_contract')]
    operations=[migrations.RunSQL(FORWARD,REVERSE),migrations.RunPython(migrations.RunPython.noop,require_unused)]
