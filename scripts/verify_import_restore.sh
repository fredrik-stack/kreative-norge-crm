#!/bin/bash
set -eu
umask 077
# Run from a clean source tree against a previously built local API image.
# The only inputs are tracked code, a disposable database and synthetic data.
dir="$(mktemp -d "${TMPDIR:-/tmp}/kn-import-restore.XXXXXXXX")"
mkdir -m 700 "$dir/src" "$dir/active" "$dir/offline" "$dir/ledger"
git archive HEAD -- manage.py config crm image_safety requirements.txt |tar -xf - -C "$dir/src"
api="${KN_TEST_API_IMAGE:-kreative-norge-crm-api:latest}"
docker image inspect "$api" --format '{{.Id}}' >/dev/null
id="$(docker run -d --rm --network none --tmpfs /var/lib/postgresql/data:rw,size=480m --env POSTGRES_DB=kn_dec_rehearsal --env POSTGRES_PASSWORD=synthetic-only postgres:16)"
trap 'docker stop "$id" >/dev/null' EXIT
for cycle in {1..40}; do
 if docker exec "$id" pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1; then break; fi
 sleep 1
done
echo "network $(docker inspect "$id" --format '{{.HostConfig.NetworkMode}}')"
db=kn_dec_rehearsal
root=/run/rehearsal
mount=active
application(){
 docker run -i --rm --network "container:$id" -e DB_NAME="$db" -e DB_HOST=127.0.0.1 -e DB_USER=postgres -e DB_PASSWORD=synthetic-only \
 -e IMPORT_PRIVATE_ROOT="$root/imports" -e IMAGE_ORIGINALS_ROOT="$root/originals" -e IMAGE_RENDITIONS_ROOT="$root/renditions" \
 -e PYTHONDONTWRITEBYTECODE=1 -v "$dir/src:/app:ro" -v "$dir/$mount:$root" -w /app "$api" python manage.py "$@"
}
mkdir -m 700 "$dir/active/"{imports,proof,originals,renditions}
application migrate --noinput -v 0
application migrate crm 0066 --noinput -v 0
application migrate --noinput -v 0
application makemigrations --check --dry-run
application shell <<'PY'
from crm.services.import_v2 import jobs
from crm.test_import_v2_start import FLAGS
from crm.test_places import PlaceTests
from django.test import override_settings
from uuid import uuid4
from crm.models import ImportJob
with override_settings(**FLAGS):
 f=PlaceTests()
 f.setUp()
 for name in ['Erased','Surviving']:
  jobs.create(user_id=f.user.pk,tenant_id=f.tenant.pk,target_tenant_id=f.tenant.pk,operation_id=uuid4(),content=('Name\n'+name+'\n').encode(),format='CSV',branch='CUSTOM',settings_value={'name':name,'reviewer_id':f.user.pk,'phone_country':'','enrichment':'NONE'})
 print('created',ImportJob.objects.count())
PY
docker exec "$id" pg_dump -U postgres -Fc kn_dec_rehearsal >"$dir/before.dump"
cp -R "$dir/active/." "$dir/offline"
application shell <<'PY'
from crm.services.import_v2 import retention
from django.utils import timezone
from datetime import timedelta
from crm.models import ImportJob
from pathlib import Path
folder=Path('/run/rehearsal/proof')
job=ImportJob.objects.order_by('id').first()
ImportJob.objects.filter(pk=job.pk).update(status='CANCELLED',updated_at=timezone.now()-timedelta(days=31))
retention.erase(job.pk,folder)
print('live jobs remaining',ImportJob.objects.count())
PY
cp "$dir/active/proof/"*.proof "$dir/offline/proof/"
digest=$(application shell -c "from crm.services.import_v2.retention import history_digest;print(history_digest('/run/rehearsal/proof'))" |tail -1)
db=restore_smoke
mount=offline
root=/run/kn-import-restore
docker exec "$id" createdb -U postgres "$db"
docker exec -i "$id" pg_restore --exit-on-error --no-owner --no-acl -U postgres -d "$db" <"$dir/before.dump"
identity=$(application shell -c "from crm.services.domain_backfill import database_identity; print(database_identity())" |tail -1)
application shell -c 'from crm.models import ImportJob; assert ImportJob.objects.count()==2'
application maintain_imports restore --database-identity "$identity" --history "$root/proof" --history-digest "$digest"
application maintain_imports restore --database-identity "$identity" --history "$root/proof" --history-digest "$digest"
application shell <<'PY'
from crm.models import ImportJob, ImportFileSnapshot, ImportErasureReceipt, ImportDraftRevision
from crm.services.import_v2 import storage
assert ImportJob.objects.count()==1 and ImportErasureReceipt.objects.count()==1
assert ImportDraftRevision.objects.get().payload['settings']['name']=='Surviving'
assert storage.verify(ImportFileSnapshot.objects.get())=='READY'
assert len(list((storage.root()/'objects').iterdir()))==1
print("RESTORE VERIFIED (2 before, 1 erased, 1 surviving, 1 receipt, 1 source, 2 passes)")
PY
