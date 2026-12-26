"""Extend 0063 without changing historic receipts, Import plans or taxonomy."""
from importlib import import_module
from django.db import migrations, models

prior = import_module("crm.migrations.0063_import_completion_and_delivery")
links = ("facebook_url", "instagram_url", "linkedin_url", "tiktok_url", "youtube_url")
guard = prior.extended.replace("'publish_phone']", "'publish_phone'," + ",".join(map(repr, links)) + "]")
stamp = prior.extended_stamp
for row in ("NEW", "OLD"):
    stamp = stamp.replace(row+".publish_phone)", row+".publish_phone," +
                          ",".join(row+"."+name for name in links) + ")")
# BEFORE join triggers require an immutable, exact delta already in this transaction.
editor = """
 IF TG_OP IN ('INSERT','DELETE') AND TG_TABLE_NAME IN
    ('crm_organization_categories','crm_organization_subcategories')
    AND EXISTS (
     SELECT 1 FROM crm_managedprofilecommit c
       JOIN crm_organization o ON o.id=c.entity_id AND o.sharing_domain_id=c.sharing_domain_id
     WHERE c.transaction_id=txid_current() AND c.entity_type='organization'
       AND c.sharing_domain_id=ANY(domains)
       AND c.entity_id=(COALESCE(new_row,old_row)->>'organization_id')::bigint
       AND (NOT o.is_published OR c.classification->'confirmed'='true'::jsonb)
       AND (c.classification->(CASE WHEN TG_OP='INSERT' THEN 'after' ELSE 'before' END)->
         (CASE WHEN TG_TABLE_NAME='crm_organization_categories' THEN 'category_ids' ELSE 'subcategory_ids' END))
         @> jsonb_build_array(COALESCE(new_row,old_row)->
            (CASE WHEN TG_TABLE_NAME='crm_organization_categories' THEN 'category_id' ELSE 'subcategory_id' END))
       AND NOT (c.classification->(CASE WHEN TG_OP='INSERT' THEN 'before' ELSE 'after' END)->
         (CASE WHEN TG_TABLE_NAME='crm_organization_categories' THEN 'category_ids' ELSE 'subcategory_ids' END))
         @> jsonb_build_array(COALESCE(new_row,old_row)->
            (CASE WHEN TG_TABLE_NAME='crm_organization_categories' THEN 'category_id' ELSE 'subcategory_id' END))
       AND crm_profile_write_authorized(c.actor_id,c.tenant_id,c.sharing_domain_id,
                                        c.entity_type,c.entity_id,c.assignment_id,c.agreement_id)
    ) THEN
   IF TG_OP='DELETE' THEN RETURN OLD; END IF; RETURN NEW;
 END IF;
"""
old_commit = prior.original("crm_profile_commit_guard")
commit = old_commit.replace(" IF NOT valid THEN", """
 IF NEW.classification IS NOT NULL THEN
   IF NEW.entity_type <> 'organization'
     OR NEW.before_token = NEW.after_token
     OR NEW.classification->'before' IS DISTINCT FROM crm_editor_categories(NEW.entity_id)
     OR NEW.classification->'after' IS NOT DISTINCT FROM NEW.classification->'before'
     OR EXISTS (SELECT 1 FROM crm_managedprofilecommit p WHERE p.transaction_id=txid_current()
       AND p.entity_type=NEW.entity_type AND p.entity_id=NEW.entity_id AND p.classification IS NOT NULL)
   THEN RAISE EXCEPTION 'Invalid classification baseline' USING ERRCODE='23514'; END IF;
   valid := true;
 END IF;
 IF NOT valid THEN""")
check = """
CREATE FUNCTION crm_editor_categories(actor bigint) RETURNS jsonb LANGUAGE sql STABLE AS $$
 SELECT jsonb_build_object(
  'category_ids', ARRAY(SELECT category_id FROM crm_organization_categories WHERE organization_id=actor ORDER BY category_id),
  'subcategory_ids', ARRAY(SELECT subcategory_id FROM crm_organization_subcategories WHERE organization_id=actor ORDER BY subcategory_id))
$$;
CREATE FUNCTION crm_editor_categories_check() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF NEW.classification->'after' IS DISTINCT FROM crm_editor_categories(NEW.entity_id)
   OR EXISTS (SELECT 1 FROM crm_organization_subcategories x JOIN crm_subcategory s ON s.id=x.subcategory_id
               WHERE x.organization_id=NEW.entity_id AND NOT EXISTS
                (SELECT 1 FROM crm_organization_categories y WHERE y.organization_id=x.organization_id AND y.category_id=s.category_id))
 THEN RAISE EXCEPTION 'Classification not committed as authorized' USING ERRCODE='23514'; END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER editor_categories_complete AFTER INSERT ON crm_managedprofilecommit
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.classification IS NOT NULL)
 EXECUTE FUNCTION crm_editor_categories_check();
"""
undo = """
DO $$ BEGIN
 IF EXISTS (SELECT 1 FROM crm_managedprofilecommit WHERE classification IS NOT NULL) THEN
   RAISE EXCEPTION 'Preserve committed classification receipts. Use a forward repair.';
 END IF;
END $$;
DROP TRIGGER editor_categories_complete ON crm_managedprofilecommit;
DROP FUNCTION crm_editor_categories_check();
DROP FUNCTION crm_editor_categories(bigint);
"""
assert commit != old_commit
related = prior.related.replace(prior.contact.AUTHORITY_CHECK, editor + prior.contact.AUTHORITY_CHECK)
assert guard != prior.extended and stamp != prior.extended_stamp and related != prior.related


class Migration(migrations.Migration):
    dependencies = [("crm", "0067_import_retention")]
    operations = [
        migrations.AddField(model_name="managedprofilecommit", name="classification",
                            field=models.JSONField(null=True, editable=False)),
        migrations.RunSQL(check + commit + guard + stamp + related,
                          prior.extended + prior.extended_stamp + prior.related + old_commit + undo),
    ]
