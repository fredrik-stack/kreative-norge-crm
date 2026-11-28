"""Verify the copied tag boundary atomically before a domain becomes managed."""
import importlib
import re

from django.db import migrations


READY_SQL = r"""
CREATE FUNCTION crm_tag_cutover_ready(d bigint) RETURNS boolean LANGUAGE sql STABLE AS $$
 WITH sources AS (
  SELECT x.id,x.tenant_id,x.name,x.slug FROM crm_tag x
  JOIN crm_tenant t ON t.id=x.tenant_id WHERE t.sharing_domain_id=d
 ), mapping AS (
  SELECT m.* FROM crm_legacyeditorialtagmapping m
  JOIN crm_sharededitorialtag t ON t.id=m.target_id WHERE t.sharing_domain_id=d
 ), expected_org AS (
  SELECT DISTINCT l.organization_id,m.target_id AS tag_id
  FROM crm_organization_tags l JOIN mapping m ON m.source_id=l.tag_id
  JOIN crm_organization o ON o.id=l.organization_id WHERE o.sharing_domain_id=d
 ), expected_person AS (
  SELECT DISTINCT l.person_id,m.target_id AS tag_id
  FROM crm_person_tags l JOIN mapping m ON m.source_id=l.tag_id
  JOIN crm_person p ON p.id=l.person_id WHERE p.sharing_domain_id=d
 ), actual_org AS (
  SELECT l.organization_id,l.tag_id FROM crm_sharedorganizationtag l
  JOIN crm_organization o ON o.id=l.organization_id WHERE o.sharing_domain_id=d
 ), actual_person AS (
  SELECT l.person_id,l.tag_id FROM crm_sharedpersontag l
  JOIN crm_person p ON p.id=l.person_id WHERE p.sharing_domain_id=d
 )
 SELECT
 NOT EXISTS(SELECT 1 FROM sources s LEFT JOIN mapping m ON m.source_id=s.id
  WHERE m.id IS NULL OR m.source_tenant_id<>s.tenant_id OR m.source_name<>s.name OR m.source_slug<>s.slug)
 AND NOT EXISTS(SELECT 1 FROM mapping m LEFT JOIN sources s ON s.id=m.source_id WHERE s.id IS NULL)
 AND NOT EXISTS(SELECT id FROM crm_sharededitorialtag WHERE sharing_domain_id=d
  EXCEPT SELECT target_id FROM mapping)
 AND NOT EXISTS(SELECT 1 FROM crm_editorialtagaudit WHERE sharing_domain_id=d)
 AND NOT EXISTS(SELECT 1 FROM crm_organization_tags l
  JOIN crm_organization o ON o.id=l.organization_id JOIN crm_tenant ot ON ot.id=o.tenant_id
  JOIN crm_tag x ON x.id=l.tag_id JOIN crm_tenant xt ON xt.id=x.tenant_id
  WHERE (o.sharing_domain_id=d OR ot.sharing_domain_id=d OR xt.sharing_domain_id=d)
   AND (o.sharing_domain_id IS DISTINCT FROM d OR ot.sharing_domain_id IS DISTINCT FROM d
    OR xt.sharing_domain_id IS DISTINCT FROM d OR o.tenant_id<>x.tenant_id))
 AND NOT EXISTS(SELECT 1 FROM crm_person_tags l
  JOIN crm_person p ON p.id=l.person_id JOIN crm_tenant pt ON pt.id=p.tenant_id
  JOIN crm_tag x ON x.id=l.tag_id JOIN crm_tenant xt ON xt.id=x.tenant_id
  WHERE (p.sharing_domain_id=d OR pt.sharing_domain_id=d OR xt.sharing_domain_id=d)
   AND (p.sharing_domain_id IS DISTINCT FROM d OR pt.sharing_domain_id IS DISTINCT FROM d
    OR xt.sharing_domain_id IS DISTINCT FROM d OR p.tenant_id<>x.tenant_id))
 AND NOT EXISTS(SELECT 1 FROM crm_sharedorganizationtag l JOIN crm_organization o ON o.id=l.organization_id
  JOIN crm_sharededitorialtag t ON t.id=l.tag_id
  WHERE (o.sharing_domain_id=d OR t.sharing_domain_id=d) AND o.sharing_domain_id IS DISTINCT FROM t.sharing_domain_id)
 AND NOT EXISTS(SELECT 1 FROM crm_sharedpersontag l JOIN crm_person p ON p.id=l.person_id
  JOIN crm_sharededitorialtag t ON t.id=l.tag_id
  WHERE (p.sharing_domain_id=d OR t.sharing_domain_id=d) AND p.sharing_domain_id IS DISTINCT FROM t.sharing_domain_id)
 AND NOT EXISTS(SELECT * FROM expected_org EXCEPT SELECT * FROM actual_org)
 AND NOT EXISTS(SELECT * FROM actual_org EXCEPT SELECT * FROM expected_org)
 AND NOT EXISTS(SELECT * FROM expected_person EXCEPT SELECT * FROM actual_person)
 AND NOT EXISTS(SELECT * FROM actual_person EXCEPT SELECT * FROM expected_person)
$$;
"""

previous = importlib.import_module("crm.migrations.0043_sharing_domain_authority")
old_body = re.search(
    r"CREATE FUNCTION crm_authority_insert_guard\(\) RETURNS trigger LANGUAGE plpgsql AS \$\$(.*?)\$\$;",
    previous.FORWARD_SQL, re.S,
).group(1)
new_body = old_body.replace("DECLARE latest bigint;", "DECLARE latest bigint; tag_ready boolean;").replace(
    " NEW.created_at:=clock_timestamp();RETURN NEW;",
    " SELECT crm_tag_cutover_ready(NEW.sharing_domain_id) INTO tag_ready;\n"
    " IF NOT tag_ready THEN\n"
    "  RAISE EXCEPTION 'Fresh verified tag cutover required' USING ERRCODE='23514';\n"
    " END IF;\n NEW.created_at:=clock_timestamp();RETURN NEW;",
)
assert new_body.count("SELECT crm_tag_cutover_ready(NEW.sharing_domain_id) INTO tag_ready;") == 1
definition = "CREATE OR REPLACE FUNCTION crm_authority_insert_guard() RETURNS trigger LANGUAGE plpgsql AS $$"
FORWARD = READY_SQL + definition + new_body + "$$;"
REVERSE = definition + old_body + "$$;\nDROP FUNCTION crm_tag_cutover_ready(bigint);"


class Migration(migrations.Migration):
    dependencies = [("crm", "0043_sharing_domain_authority")]
    operations = [
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(migrations.RunPython.noop, previous.require_unused),
    ]
