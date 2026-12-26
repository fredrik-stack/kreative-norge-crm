"""Historical import is read-only. The old API stays closed even on flag rollback."""
from pathlib import PurePosixPath

from django.conf import settings
from django.db import transaction, connection
from django.db.models import Count
from django.http import FileResponse, HttpResponse
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from crm.import_v2_views import DraftView
from crm.models import ExportJob, ImportJob, SharingDomainAuthority
from crm.serializers import ExportJobSerializer, ImportRowSerializer
from crm.services.import_v2 import jobs
from crm.services import sharing_access


def _available(job, field):
    if not field:
        return False
    expected = PurePosixPath(f"imports/tenant_{job.tenant_id}/job_{job.pk}")
    path = PurePosixPath(field.name)
    if '..' in path.parts or expected not in path.parents:
        return False
    try:
        return field.storage.exists(field.name)
    except (OSError, ValueError):
        return False


def _history(user_id, tenant_id):
    domain, _ = jobs.authorize(user_id=user_id, tenant_id=tenant_id)
    if not SharingDomainAuthority.objects.filter(sharing_domain=domain).exists():
        raise NotFound()
    return ImportJob.objects.filter(tenant_id=tenant_id, created_by_id=user_id, workflow_version=1)


class HistoryView(DraftView):
    def get(self, request, tenant_id, job_id=None):
        with jobs.boundary():
            query = _history(**self.ctx(request, tenant_id))
            if job_id is None:
                result = []
                for job in query.annotate(row_count=Count("rows")).order_by("-created_at", "-pk"):
                    result.append(dict(id=job.pk, name=job.filename, status=job.status,
                        created_at=job.created_at, updated_at=job.updated_at, committed_at=job.committed_at,
                        source_available=_available(job, job.file), row_count=job.row_count,
                        preview_available=_available(job, job.preview_report_file),
                        error_available=_available(job, job.error_report_file)))
                return Response(result)
            job = query.filter(pk=job_id).first()
            if not job:
                raise NotFound()
            try:
                after = int(request.query_params.get('after', '0'))
                if not 0 <= after < 2**31:
                    raise ValueError
            except ValueError:
                raise NotFound() from None
            rows = list(job.rows.filter(row_number__gt=after).order_by('row_number').prefetch_related("decisions")[:51])
            return Response(dict(summary=job.summary_json, rows=ImportRowSerializer(rows[:50], many=True).data,
                                 next=rows[49].row_number if len(rows) > 50 else None))


class HistoryReportView(DraftView):
    def get(self, request, tenant_id, job_id, kind):
        with jobs.boundary():
            job = _history(**self.ctx(request, tenant_id)).filter(pk=job_id).first()
            if not job:
                raise NotFound()
            report = {'preview': job.preview_report_file, 'errors': job.error_report_file}.get(kind)
            if _available(job, report):
                try:
                    return FileResponse(report.open('rb'), as_attachment=True,
                                        filename=f"import-{job.pk}-{kind}{PurePosixPath(report.name).suffix}",
                                        content_type='application/octet-stream')
                except OSError:
                    raise NotFound() from None
            if kind != 'issues':
                raise NotFound()
            # Generate a fresh extract from the surviving rows, never write back a report.
            from importlib import import_module
            render_issues = import_module("crm.services.import.reporting").render_issues
            response = HttpResponse(render_issues(job.rows.order_by('row_number')), content_type='text/csv; charset=utf-8')
            response['Content-Disposition'] = f'attachment; filename="import-{job.pk}-avvik.csv"'
            return response


class ManagedExportView(DraftView):
    """Preserve the scoped export queue independently of the import feature switch."""
    def _jobs(self, request, tenant_id):
        if not settings.SHARING_ACCESS_ENABLED or not settings.STRICT_TENANT_ACCESS_ENABLED:
            raise PermissionDenied()
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL lock_timeout='2s'")
        domain, _ = jobs._authorize_locked_scope(user_id=request.user.pk, tenant_id=tenant_id,
                                   capability=sharing_access.Capability.MANAGE_EXPORT_QUEUE)
        if not SharingDomainAuthority.objects.filter(sharing_domain=domain).exists():
            raise NotFound()
        return ExportJob.objects.filter(tenant_id=tenant_id)

    @transaction.atomic
    def get(self, request, tenant_id, job_id=None):
        query = self._jobs(request, tenant_id)
        if job_id is None:
            return Response(ExportJobSerializer(query, many=True).data)
        job = query.filter(pk=job_id).first()
        if not job:
            raise NotFound()
        return Response(ExportJobSerializer(job).data)

    @transaction.atomic
    def post(self, request, tenant_id, job_id=None):
        if job_id is not None:
            raise NotFound()
        self._jobs(request, tenant_id)
        serializer = ExportJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(tenant_id=tenant_id, created_by=request.user)
        return Response(serializer.data, status=201)
