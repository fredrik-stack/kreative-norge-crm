"""Extend 0068 for authorized person edits. Unchanged rows have no email choice."""
from importlib import import_module
from django.db import migrations, models

previous = import_module("crm.migrations.0068_editor_profile_fields")
links = ("website_url", *previous.links)
guard = previous.guard.replace("ARRAY['full_name']", "ARRAY['full_name'," + ",".join(map(repr, links)) + "]")
stamp = previous.stamp.replace("NEW.full_name IS DISTINCT FROM OLD.full_name;", """
    NEW.full_name IS DISTINCT FROM OLD.full_name OR
    (NEW.sharing_domain_id IS NOT NULL AND crm_domain_managed(NEW.sharing_domain_id)
     AND (NEW.website_url,NEW.instagram_url,NEW.tiktok_url,NEW.linkedin_url,NEW.facebook_url,NEW.youtube_url)
     IS DISTINCT FROM (OLD.website_url,OLD.instagram_url,OLD.tiktok_url,OLD.linkedin_url,OLD.facebook_url,OLD.youtube_url));""")
# Same authorization and exact before/after validation as 0068. Person
# classification has no public projection or publication switch.
person_related = previous.editor.replace("organization", "person").replace(
    "AND (NOT o.is_published OR c.classification->'confirmed'='true'::jsonb)", "")
related = previous.related.replace(previous.editor, previous.editor + person_related)
commit = previous.commit.replace("NEW.entity_type <> 'organization'", "NEW.entity_type NOT IN ('organization','person')").replace(
    "crm_editor_categories(NEW.entity_id)",
    "(CASE WHEN NEW.entity_type='person' THEN crm_person_categories(NEW.entity_id) ELSE crm_editor_categories(NEW.entity_id) END)")
person_check = previous.check.replace("crm_editor_categories", "crm_person_categories").replace(
    "crm_organization_", "crm_person_").replace("organization_id", "person_id").split("CREATE CONSTRAINT TRIGGER")[0]
# An office-only receipt cannot authorize any shared contact, title or name mutation.
contact = previous.prior.contact.FORWARD.split("CREATE FUNCTION crm_contact_managed_guard()", 1)[1].split("END $$;", 1)[0]
old_guard = "CREATE OR REPLACE FUNCTION crm_contact_managed_guard()" + contact + "END $$;"
contact_guard = old_guard.replace("c.transaction_id=txid_current()", "c.office_only IS NOT TRUE AND c.transaction_id=txid_current()")
assert contact_guard != old_guard
check = """
DROP TRIGGER editor_categories_complete ON crm_managedprofilecommit;
CREATE CONSTRAINT TRIGGER editor_categories_complete AFTER INSERT ON crm_managedprofilecommit
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.classification IS NOT NULL AND NEW.entity_type='organization')
 EXECUTE FUNCTION crm_editor_categories_check();
CREATE CONSTRAINT TRIGGER person_categories_complete AFTER INSERT ON crm_managedprofilecommit
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.classification IS NOT NULL AND NEW.entity_type='person')
 EXECUTE FUNCTION crm_person_categories_check();
CREATE FUNCTION crm_office_email_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE edge record; assigned bigint;
BEGIN
 IF NEW.office_only IS TRUE AND (NEW.office_emails IS NULL OR NEW.organization_ids <> '[]'::jsonb OR NEW.created_person) THEN
   RAISE EXCEPTION 'Private receipt must only contain preferences' USING ERRCODE='23514';
 END IF;
 IF jsonb_typeof(NEW.office_emails) <> 'object' OR NEW.office_emails='{}'::jsonb THEN
   RAISE EXCEPTION 'Invalid preference set' USING ERRCODE='23514';
 END IF;
 FOR edge IN SELECT * FROM jsonb_each(NEW.office_emails) LOOP
   SELECT a.id INTO assigned FROM crm_organizationperson r
   JOIN crm_organizationtenantassignment a ON a.organization_id=r.organization_id
    WHERE a.tenant_id=NEW.tenant_id AND r.sharing_domain_id=NEW.sharing_domain_id
    AND r.person_id=NEW.person_id AND r.id::text=edge.key;
   IF assigned IS NULL OR jsonb_typeof(edge.value)<>'array' OR jsonb_array_length(edge.value)>100
    OR jsonb_array_length(edge.value)<>(SELECT count(DISTINCT c.id)
      FROM jsonb_array_elements(edge.value) choice
      JOIN crm_personcontact c ON to_jsonb(c.id)=choice.value AND c.person_id=NEW.person_id AND c.type='EMAIL')
   THEN RAISE EXCEPTION 'Email choice requires assigned relationship and own channels' USING ERRCODE='23514';
   END IF;
 END LOOP;
 RETURN NEW;
END $$;
CREATE TRIGGER office_email_authorized BEFORE INSERT ON crm_contactwritecommit
 FOR EACH ROW WHEN (NEW.office_emails IS NOT NULL OR NEW.office_only IS TRUE) EXECUTE FUNCTION crm_office_email_guard();
"""
undo = """
DO $$ BEGIN
 IF EXISTS (SELECT 1 FROM crm_contactwritecommit WHERE office_emails IS NOT NULL)
 OR EXISTS (SELECT 1 FROM crm_managedprofilecommit WHERE classification IS NOT NULL AND entity_type='person')
 THEN RAISE EXCEPTION 'Keep office email and person classification history. Use forward repair.'; END IF;
END $$;
DROP TRIGGER office_email_authorized ON crm_contactwritecommit;
DROP FUNCTION crm_office_email_guard();
DROP TRIGGER person_categories_complete ON crm_managedprofilecommit;
DROP TRIGGER editor_categories_complete ON crm_managedprofilecommit;
DROP FUNCTION crm_person_categories_check();
DROP FUNCTION crm_person_categories(bigint);
CREATE CONSTRAINT TRIGGER """ + previous.check.split("CREATE CONSTRAINT TRIGGER")[1]
assert guard != previous.guard and stamp != previous.stamp and related != previous.related and commit != previous.commit
assert "is_published" not in person_related


class Migration(migrations.Migration):
    dependencies = [("crm", "0069_site_search_seats")]
    operations = [
        migrations.AddField(model_name="contactwritecommit", name="office_only",
                            field=models.BooleanField(null=True, editable=False)),
        migrations.AddField(model_name="contactwritecommit", name="office_emails",
                            field=models.JSONField(null=True, editable=False)),
        migrations.RunSQL(person_check + check + contact_guard + commit + guard + stamp + related,
                          old_guard + previous.commit + previous.guard + previous.stamp + previous.related + undo),
    ]
