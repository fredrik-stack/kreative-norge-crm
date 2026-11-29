"""One-way authority requires exact, committed private-data and image-home preparation."""
import importlib
from django.db import migrations

READY_SQL = r"""CREATE FUNCTION crm_profile_cutover_ready(d bigint) RETURNS boolean LANGUAGE sql STABLE AS $$
 WITH profiles AS (
  SELECT 'organization'::text kind,o.id,o.tenant_id,o.sharing_domain_id,o.note,t.sharing_domain_id tenant_domain
  FROM crm_organization o JOIN crm_tenant t ON t.id=o.tenant_id
  WHERE o.sharing_domain_id=d OR t.sharing_domain_id=d
  UNION ALL
  SELECT 'person',p.id,p.tenant_id,p.sharing_domain_id,p.note,t.sharing_domain_id
  FROM crm_person p JOIN crm_tenant t ON t.id=p.tenant_id
  WHERE p.sharing_domain_id=d OR t.sharing_domain_id=d
 ), assignments AS (
  SELECT 'organization'::text kind,a.id,a.organization_id profile_id,a.tenant_id FROM crm_organizationtenantassignment a
  UNION ALL
  SELECT 'person',a.id,a.person_id,a.tenant_id FROM crm_persontenantassignment a
 ), overlays AS (
  SELECT 'organization'::text kind,'organizationnoteoverlay'::text model,n.id,n.assignment_id,a.organization_id profile_id,a.tenant_id,n.note,n.revision,n.is_deleted
  FROM crm_organizationnoteoverlay n JOIN crm_organizationtenantassignment a ON a.id=n.assignment_id
  UNION ALL
  SELECT 'person','personnoteoverlay',n.id,n.assignment_id,a.person_id,a.tenant_id,n.note,n.revision,n.is_deleted
  FROM crm_personnoteoverlay n JOIN crm_persontenantassignment a ON a.id=n.assignment_id
 ), own AS (
  SELECT p.*,a.id assignment_id FROM profiles p
  LEFT JOIN assignments a ON a.kind=p.kind AND a.profile_id=p.id AND a.tenant_id=p.tenant_id
 )
 SELECT
 NOT EXISTS(SELECT 1 FROM own WHERE sharing_domain_id IS DISTINCT FROM d OR tenant_domain IS DISTINCT FROM d OR assignment_id IS NULL)
 AND NOT EXISTS(SELECT 1 FROM assignments a JOIN profiles p ON p.kind=a.kind AND p.id=a.profile_id JOIN crm_tenant t ON t.id=a.tenant_id WHERE t.sharing_domain_id IS DISTINCT FROM d)
 AND NOT EXISTS(SELECT 1 FROM own p JOIN overlays n ON n.kind=p.kind AND n.profile_id=p.id WHERE p.note IS NULL OR n.assignment_id<>p.assignment_id OR n.note IS DISTINCT FROM p.note OR n.revision<>0 OR n.is_deleted)
 AND NOT EXISTS(SELECT 1 FROM own p WHERE p.note IS NOT NULL AND NOT EXISTS(
  SELECT 1 FROM overlays n WHERE n.kind=p.kind AND n.profile_id=p.id AND n.assignment_id=p.assignment_id
   AND n.note IS NOT DISTINCT FROM p.note AND n.revision=0 AND NOT n.is_deleted
   AND EXISTS(SELECT 1 FROM crm_tenantnotecopybatch b WHERE b.state='COMMITTED_VERIFIED'
    AND b.receipt#>'{request,mapping,domain,id}'=to_jsonb(d)
    AND b.receipt#>'{request,mapping,tenants}' @> jsonb_build_array(jsonb_build_object('id',p.tenant_id))
    AND EXISTS(SELECT 1 FROM jsonb_array_elements(CASE WHEN jsonb_typeof(b.receipt->'changes')='array' THEN b.receipt->'changes' ELSE '[]'::jsonb END) x
     WHERE x @> jsonb_build_object('model',n.model,'id',n.id,'assignment_id',n.assignment_id,'profile_id',p.id)))
 ))
 AND NOT EXISTS(SELECT 1 FROM own p WHERE p.kind='organization' AND NOT EXISTS(
  SELECT 1 FROM crm_organizationimagehome h WHERE h.organization_id=p.id AND h.assignment_id=p.assignment_id AND h.revision=1
   AND EXISTS(SELECT 1 FROM crm_imagehomeaudit a WHERE a.organization_id=p.id AND a.sharing_domain_id=d AND a.action='establish' AND a.home_assignment_id=p.assignment_id AND a.home_tenant_id=p.tenant_id AND a.revision=1 AND a.previous_home_assignment_id IS NULL)
 ))
 AND NOT EXISTS(SELECT 1 FROM crm_privatenoteaudit WHERE sharing_domain_id=d)
 AND NOT EXISTS(SELECT 1 FROM crm_canonicalwriteaudit WHERE sharing_domain_id=d)
 AND NOT EXISTS(SELECT 1 FROM crm_managedprofilecommit WHERE sharing_domain_id=d)
 AND NOT EXISTS(SELECT 1 FROM crm_managedimagewriteaudit WHERE sharing_domain_id=d)
 AND NOT EXISTS(SELECT 1 FROM crm_organization_internal_tags l JOIN crm_organization p ON p.id=l.organization_id JOIN crm_tenant pt ON pt.id=p.tenant_id JOIN crm_internaltag x ON x.id=l.internaltag_id JOIN crm_tenant xt ON xt.id=x.tenant_id WHERE (p.sharing_domain_id=d OR pt.sharing_domain_id=d OR xt.sharing_domain_id=d) AND (p.sharing_domain_id IS DISTINCT FROM d OR pt.sharing_domain_id IS DISTINCT FROM d OR xt.sharing_domain_id IS DISTINCT FROM d OR p.tenant_id<>x.tenant_id))
 AND NOT EXISTS(SELECT 1 FROM crm_person_internal_tags l JOIN crm_person p ON p.id=l.person_id JOIN crm_tenant pt ON pt.id=p.tenant_id JOIN crm_internaltag x ON x.id=l.internaltag_id JOIN crm_tenant xt ON xt.id=x.tenant_id WHERE (p.sharing_domain_id=d OR pt.sharing_domain_id=d OR xt.sharing_domain_id=d) AND (p.sharing_domain_id IS DISTINCT FROM d OR pt.sharing_domain_id IS DISTINCT FROM d OR xt.sharing_domain_id IS DISTINCT FROM d OR p.tenant_id<>x.tenant_id))
$$;
"""
previous = importlib.import_module('crm.migrations.0044_canonical_public_tag_fence')
old_body = previous.new_body
new_body = old_body.replace('DECLARE latest bigint; tag_ready boolean;', 'DECLARE latest bigint; tag_ready boolean; profile_ready boolean;').replace(
    ' NEW.created_at:=clock_timestamp();RETURN NEW;',
    " SELECT crm_profile_cutover_ready(NEW.sharing_domain_id) INTO profile_ready;\n"
    " IF NOT profile_ready THEN RAISE EXCEPTION 'Fresh verified profile cutover required' USING ERRCODE='23514'; END IF;\n"
    ' NEW.created_at:=clock_timestamp();RETURN NEW;',
)
assert new_body.count('SELECT crm_profile_cutover_ready(NEW.sharing_domain_id) INTO profile_ready;') == 1
prefix = 'CREATE OR REPLACE FUNCTION crm_authority_insert_guard() RETURNS trigger LANGUAGE plpgsql AS $$'
FORWARD = READY_SQL + prefix + new_body + '$$;'
REVERSE = prefix + old_body + '$$; DROP FUNCTION crm_profile_cutover_ready(bigint);'

def reverse_empty(apps,schema_editor):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute('SHOW transaction_isolation')
        if cursor.fetchone()[0]!='read committed':
            raise RuntimeError('Cutover reverse requires READ COMMITTED.')
        cursor.execute("SET LOCAL lock_timeout='2s'")
        cursor.execute("SET LOCAL statement_timeout='30s'")
        cursor.execute('LOCK TABLE crm_sharingdomainauthority IN ACCESS EXCLUSIVE MODE')
        cursor.execute('SELECT EXISTS(SELECT 1 FROM crm_sharingdomainauthority)')
        if cursor.fetchone()[0]:
            raise RuntimeError('Cannot reverse managed cutover readiness after authority transition.')

class Migration(migrations.Migration):
    dependencies = [('crm','0047_managed_image_home_bridge')]
    operations = [migrations.RunSQL(FORWARD,REVERSE),migrations.RunPython(migrations.RunPython.noop,reverse_empty)]
