from django.db import DatabaseError
from rest_framework.response import Response
from rest_framework.views import APIView

from crm.permissions import TenantScopedPermission
from crm.services import canonical_writer, managed_profiles, organization_archive, shared_editorial_tags


class ActorArchiveView(APIView):
    permission_classes = [TenantScopedPermission]
    http_method_names = ["get", "post", "head", "options"]

    def finalize_response(self, *args, **kwargs):
        response = super().finalize_response(*args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def handle_exception(self, exc):
        if isinstance(exc, organization_archive.ArchiveConflict):
            return Response({"detail": "Grunnlaget er endret. Kontroller aktøren på nytt."}, status=409)
        if isinstance(exc, (canonical_writer.CanonicalWriteError, managed_profiles.ManagedProfileError,
                            shared_editorial_tags.SharedTagError, DatabaseError)):
            if isinstance(exc, DatabaseError) or str(exc) == "WRITE_OUTCOME_REQUIRES_READBACK":
                return Response({"detail": "Kontroller arkivet før neste handling."}, status=503)
            return Response({"detail": "Kontroller tilgang og godkjent avtale."}, status=403)
        return super().handle_exception(exc)

    def get(self, request, tenant_id, actor_id=None):
        if actor_id is None:
            return Response(organization_archive.archived_list(request.user, tenant_id))
        return Response(organization_archive.inspect_or_apply(request.user, tenant_id, actor_id))

    def post(self, request, tenant_id, actor_id=None):
        if actor_id is None:
            return Response(status=405)
        return Response(organization_archive.inspect_or_apply(request.user, tenant_id, actor_id, request.data))
