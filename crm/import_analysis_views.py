from rest_framework.response import Response

from crm.import_v2_views import DraftView
from crm.services.import_v2 import analysis


class AnalysisView(DraftView):
    def get(self, request, tenant_id, job_id):
        return Response(analysis.status(job_id=job_id, **self.ctx(request, tenant_id)))

    def post(self, request, tenant_id, job_id):
        keys = ("operation_id", "expected_revision")
        command = self.data(request, keys + (("selection",) if "selection" in request.data else ()))
        return Response(
            analysis.start(job_id=job_id, **self.ctx(request, tenant_id), **command),
            status=202,
        )

    def handle_exception(self, error):
        if isinstance(error, analysis.AnalysisError) and str(error) == "ANALYSIS_ALREADY_STARTED":
            return Response({"code": str(error)}, status=409)
        return super().handle_exception(error)


class SearchSelectionView(DraftView):
    def get(self, request, tenant_id, job_id):
        from crm.services.import_v2 import search_selection
        return Response(search_selection.preview(job_id=job_id, **self.ctx(request, tenant_id)))

    def post(self, request, tenant_id, job_id):
        from crm.services.import_v2 import search_selection
        keys = ("revision", "ordinal", "expected_revision", "purpose")
        command = self.data(request, keys + (("feedback",) if "feedback" in request.data else ()))
        return Response(search_selection.dispatch(job_id=job_id, **self.ctx(request, tenant_id), **command))


class AnalysisReadBackView(DraftView):
    def post(self, request, tenant_id, job_id):
        command = self.data(request, ("operation_id",))
        return Response(analysis.status(job_id=job_id, **self.ctx(request, tenant_id), **command))


class AnalysisResultView(DraftView):
    def get(self, request, tenant_id, job_id):
        try:
            revision = int(request.query_params.get("revision", ""))
            offset = int(request.query_params.get("offset", "0"))
        except ValueError:
            return Response({"code": "INVALID_DRAFT_COMMAND"}, status=400)
        return Response(analysis.result_page(job_id=job_id, revision=revision, offset=offset,
                                             group=request.query_params.get("group"), kind=request.query_params.get("kind"),
                                             **self.ctx(request, tenant_id)))
