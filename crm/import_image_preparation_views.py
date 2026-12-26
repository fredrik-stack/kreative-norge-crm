import json

from rest_framework.response import Response

from crm.import_v2_views import DraftView
from crm.services.images.processing import MAX_SOURCE_BYTES
from crm.services.import_v2 import image_preparation as images


class ImageView(DraftView):
    def scope(self, request, tenant_id, job_id, ordinal, values):
        try:
            organization = values.get('organization_id')
            if type(values['revision']) is bool or type(organization) is bool:
                raise TypeError
            revision = int(values['revision'])
            organization_id = int(organization) if organization not in (None, '') else None
        except (ValueError, TypeError, KeyError):
            raise images.ImagePreparationError('INVALID_DRAFT_COMMAND') from None
        if revision < 1 or organization_id is not None and organization_id < 1:
            raise images.ImagePreparationError('INVALID_DRAFT_COMMAND')
        return dict(job_id=job_id, ordinal=ordinal, revision=revision, organization_id=organization_id,
                    **self.ctx(request, tenant_id))


class ImagePreparationView(ImageView):
    def get(self, request, tenant_id, job_id, ordinal):
        return Response(images.current(**self.scope(request, tenant_id, job_id, ordinal, request.query_params)))

    def post(self, request, tenant_id, job_id, ordinal):
        upload = None
        if request.FILES:
            if set(request.data) != {'command', 'file'}:
                raise images.ImagePreparationError('INVALID_DRAFT_COMMAND')
            try:
                values = json.loads(request.data['command'])
            except (TypeError, ValueError):
                raise images.ImagePreparationError('INVALID_DRAFT_COMMAND') from None
            selected = request.FILES.get('file')
            if selected is None or not 0 < selected.size <= MAX_SOURCE_BYTES:
                raise images.ImagePreparationError('INVALID_IMAGE_SOURCE')
            upload = selected.read(MAX_SOURCE_BYTES + 1)
        else:
            values = request.data
        required = {'kind', 'revision', 'organization_id', 'operation_id'}
        optional = {'options', 'url', 'candidate_ref'}
        if not isinstance(values, dict) or not required <= set(values) or set(values) - required - optional:
            raise images.ImagePreparationError('INVALID_DRAFT_COMMAND')
        kind = values['kind']
        if (kind == 'UPLOAD') != (upload is not None) or (kind == 'DIRECT_URL') != bool(values.get('url')) or (
            kind == 'DISCOVERED') != bool(values.get('candidate_ref')):
            raise images.ImagePreparationError('INVALID_IMAGE_SOURCE')
        scope = self.scope(request, tenant_id, job_id, ordinal, values)
        return Response(images.prepare(kind=kind, operation_id=values['operation_id'], options=values.get('options'),
                                       upload=upload, url=values.get('url'), candidate_ref=values.get('candidate_ref'), **scope), status=201)


class ImageRenewalView(ImageView):
    def post(self, request, tenant_id, job_id, ordinal):
        from crm.services.import_v2.image_renewal import renew
        optional = {"failed_refs", "query"}.intersection(request.data) if isinstance(request.data, dict) else set()
        values = self.data(request, {"revision", "organization_id", "operation_id"} | optional)
        scope = self.scope(request, tenant_id, job_id, ordinal, values)
        return Response(renew(operation_id=values["operation_id"], **{key: values[key] for key in optional}, **scope))


class ImageApprovalView(ImageView):
    def post(self, request, tenant_id, job_id, ordinal):
        values = self.data(request, ('preparation_id', 'operation_id', 'expected_revision', 'rights', 'alt_text', 'credit',
                                     'revision', 'organization_id'))
        scope = self.scope(request, tenant_id, job_id, ordinal, values)
        arguments = {key: values[key] for key in ('preparation_id', 'operation_id', 'expected_revision', 'rights', 'alt_text', 'credit')}
        return Response(images.approve(**arguments, **scope))


class ImageCandidatePreviewView(ImageView):
    def get(self, request, tenant_id, job_id, ordinal, candidate_ref):
        scope = self.scope(request, tenant_id, job_id, ordinal, request.query_params)
        return images.preview_candidate(candidate_ref=candidate_ref, **scope)


class ImageRenditionView(ImageView):
    def get(self, request, tenant_id, job_id, ordinal, preparation_id, variant):
        scope = self.scope(request, tenant_id, job_id, ordinal, request.query_params)
        return images.preview(preparation_id=preparation_id, variant=variant, **scope)
