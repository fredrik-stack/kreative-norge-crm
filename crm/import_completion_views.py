from rest_framework.response import Response

from crm.import_v2_views import DraftView
from crm.services.import_v2 import completion


class FinalView(DraftView):
    def get(self, request, tenant_id, job_id):
        try:
            revision = int(request.query_params.get("revision", ""))
        except ValueError:
            raise completion.CompletionError("INVALID_PLAN") from None
        return Response(completion.plan(revision=revision, job_id=job_id, **self.ctx(request, tenant_id)))

    def post(self, request, tenant_id, job_id):
        data = self.data(request, ("revision", "operation_id", "version", "public_confirmation"))
        return Response(completion.finish(**data, job_id=job_id, **self.ctx(request, tenant_id)))


class ResultView(DraftView):
    def get(self, request, tenant_id, job_id):
        return Response(completion.result(job_id=job_id, **self.ctx(request, tenant_id)))

    def post(self, request, tenant_id, job_id):
        return Response(completion.deliver(**self.data(request, ("ordinal",)), job_id=job_id, **self.ctx(request, tenant_id)))


class ReportView(DraftView):
    def get(self, request, tenant_id, job_id):
        response = Response(completion.report(job_id=job_id, **self.ctx(request, tenant_id)))
        response["Content-Disposition"] = f'attachment; filename="import-{job_id}.json"'
        return response
