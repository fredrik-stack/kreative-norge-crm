from rest_framework.response import Response
from rest_framework.exceptions import NotAuthenticated

from crm.import_v2_views import DraftView
from crm.services.import_v2 import review, review_queue


class ReviewQueueView(DraftView):
    def get(self, request, tenant_id, job_id):
        params = request.query_params
        try:
            revision = int(params.get("revision", ""))
            offset = int(params.get("offset", "0"))
            anchor = int(params["anchor"]) if "anchor" in params else None
            locate = int(params["locate"]) if "locate" in params else None
        except ValueError:
            return Response({"code": "INVALID_REVIEW_FILTER"}, status=400)
        return Response(review_queue.page(
            job_id=job_id, revision=revision, cards=params.get("cards") == "1", offset=offset, anchor=anchor, locate=locate,
            direction=params.get("direction"), query=params.get("q", ""), filter_name=params.get("filter", "ALL"),
            **self.ctx(request, tenant_id),
        ))


class ReviewCandidateView(DraftView):
    def get(self, request, tenant_id, job_id, ordinal):
        try:
            revision = int(request.query_params.get("revision", ""))
        except ValueError:
            return Response({"code": "INVALID_REVIEW_COMMAND"}, status=400)
        return Response(review.detail(job_id=job_id, ordinal=ordinal, revision=revision, card=request.query_params.get("card")=="1", **self.ctx(request, tenant_id)))

    def put(self, request, tenant_id, job_id, ordinal):
        command = self.data(request, ("revision", "expected_revision", "operation_id", "command"))
        return Response(review.save(job_id=job_id, ordinal=ordinal, card=request.query_params.get("card")=="1", **self.ctx(request, tenant_id), **command))

    def handle_exception(self, error):
        if isinstance(error, NotAuthenticated):
            return Response({"code":"EDITOR_SESSION_REQUIRED"}, status=403)
        if isinstance(error, review.ReviewBlocked):
            return Response({"code": str(error), "problems": error.problems}, status=409)
        if isinstance(error, review.ReviewError) and str(error) in ("REVIEW_ANALYSIS_REQUIRED", "REVIEW_CANDIDATE_EXCLUDED"):
            return Response({"code": str(error)}, status=409)
        return super().handle_exception(error)


class ReviewReadBackView(ReviewCandidateView):
    http_method_names = ["post", "options"]

    def post(self, request, tenant_id, job_id, ordinal):
        command = self.data(request, ("revision", "operation_id"))
        return Response(review.read_back(job_id=job_id, ordinal=ordinal, card=request.query_params.get("card")=="1", **self.ctx(request, tenant_id), **command))


class ReviewProfileSearchView(ReviewCandidateView):
    http_method_names = ["post", "options"]

    def post(self, request, tenant_id, job_id, ordinal):
        from crm.services.import_v2 import live_matches

        command = self.data(request, ("revision", "expected_revision", "query"))
        return Response(live_matches.search(job_id=job_id, ordinal=ordinal, **self.ctx(request, tenant_id), **command))


class ReviewSiteSearchView(ReviewCandidateView):
    http_method_names = ["post", "options"]

    def post(self, request, tenant_id, job_id, ordinal):
        from crm.services.import_v2 import site_search
        keys = ("revision", "public_name", "expected_revision")
        if isinstance(request.data, dict) and "purpose" in request.data:
            keys += ("purpose",)
        command = self.data(request, keys)
        return Response(site_search.search(job_id=job_id, ordinal=ordinal, **self.ctx(request, tenant_id), **command))


class ReviewOfficialSiteView(ReviewCandidateView):
    http_method_names = ["post", "options"]

    def post(self, request, tenant_id, job_id, ordinal):
        from crm.services.import_v2 import official_site
        command = self.data(request, ("revision", "expected_revision", "website", "confirmed"))
        return Response(official_site.lookup(job_id=job_id, ordinal=ordinal, **self.ctx(request, tenant_id), **command))


class ReviewModelView(ReviewCandidateView):
    http_method_names = ["get", "options"]

    def get(self, request, tenant_id, job_id, ordinal):
        from crm.services.import_v2 import model_trial
        try:
            revision = int(request.query_params.get("revision", ""))
            expected = int(request.query_params.get("expected_revision", ""))
        except ValueError:
            return Response({"code": "INVALID_REVIEW_COMMAND"}, status=400)
        scope = self.ctx(request, tenant_id)
        with review._current(job_id=job_id, revision=revision, **scope) as (state, run):
            result = model_trial.result(state, run, ordinal, scope["user_id"], expected)
        return Response(result, headers={"Cache-Control": "private, no-store"})


class ReviewRegistrySearchView(ReviewCandidateView):
    http_method_names = ["post", "options"]

    def post(self, request, tenant_id, job_id, ordinal):
        from crm.services.import_v2 import registry_search
        command = self.data(request, ("revision", "public_name", "expected_revision"))
        return Response(registry_search.search(job_id=job_id, ordinal=ordinal, **self.ctx(request, tenant_id), **command))


class ReviewPlaceLookupView(ReviewCandidateView):
    http_method_names = ["post", "options"]

    def post(self, request, tenant_id, job_id, ordinal):
        from crm.services.import_v2 import place_lookup
        command = self.data(request, ("revision", "expected_revision", "query", "public_place"))
        return Response(place_lookup.search(job_id=job_id, ordinal=ordinal, **self.ctx(request, tenant_id), **command))
