"""ADR-013 §5. One durable completion and separately retryable deliveries."""
from contextlib import contextmanager
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError, ObjectDoesNotExist
from django.db import connection
from django.utils import timezone

from crm.models import ImportCompletion, ImportDelivery, ImportJob
from crm.services import (canonical_assignments, canonical_writer, contact_writes, image_home,
                          managed_profiles, place_relations, places, shared_editorial_tags as tags)
from crm.services.images import home_access, publication, selections
from crm.services.phone_writes import PhoneWriteValidationError
from . import completion_plan, completion_taxonomy, completion_writes, jobs, review, storage


class CompletionError(jobs.DraftError):
    pass


@contextmanager
def _errors():
    try:
        yield
    except (canonical_assignments.AssignmentError, canonical_writer.CanonicalWriteError,
            contact_writes.ContactWriteError, image_home.ImageHomeError, managed_profiles.ManagedProfileError,
            tags.SharedTagError, places.PlaceError, place_relations.RelationError) as error:
        raise CompletionError(str(error)) from None
    except OSError:
        raise CompletionError("IMPORT_FILE_UNAVAILABLE") from None
    except (PermissionDenied, ObjectDoesNotExist, ValidationError, PhoneWriteValidationError,
            selections.ImageSelectionError, publication.ImagePublicationError):
        raise CompletionError("COMPLETION_CONTEXT_CHANGED") from None


def _result(row):
    return dict(row.result, committed=True, operation_id=str(row.operation_id), saved_at=row.created_at.isoformat(),
                pending=list(row.deliveries.filter(completed_at=None).order_by("ordinal").values_list("ordinal", flat=True)))


def _receipt(job_id, user_id, tenant_id):
    domain, decision = jobs.authorize(user_id=user_id, tenant_id=tenant_id, reviewer_for_job=job_id)
    state, current = jobs._state(job_id, user_id, tenant_id)
    if state.sharing_domain_id != domain.pk or current.payload["settings"]["reviewer_id"] != user_id:
        raise CompletionError("ACCESS_DENIED")
    receipt = ImportCompletion.objects.filter(job_id=job_id, actor_id=user_id).first()
    if receipt and receipt.run.agreement_id != decision.agreement_id:
        raise CompletionError("ACCESS_DENIED")
    return receipt


def result(**scope):
    with jobs.boundary():
        receipt = _receipt(**scope)
        return _result(receipt) if receipt else {"committed": False}


def plan(**scope):
    with _errors(), review._current(**scope) as (state, run):
        return completion_plan.build(state, run, scope["user_id"])[0]


def finish(*, revision, operation_id, version, public_confirmation, **scope):
    review.enabled()
    operation = jobs.operation(operation_id)
    digest = jobs.digest([scope, revision, version, public_confirmation])
    if not isinstance(version, str) or len(version) != 64 or type(revision) is not int:
        raise CompletionError("INVALID_PLAN")
    with _errors(), storage.storage_lock(shared=True), jobs.boundary():
        # Acquire the same table fences as managed profile edits before domain,
        # reviewer and job locks. This serializes concurrent completion attempts.
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL lock_timeout='90s'")
            cursor.execute("SET LOCAL statement_timeout='100s'")
            for table in sorted(tags.NEW_TABLES | set(tags.PRIVATE_TABLES) |
                                {"crm_tag", "crm_organization_tags", "crm_person_tags"}):
                cursor.execute(f'LOCK TABLE "{table}" IN SHARE ROW EXCLUSIVE MODE')
        receipt = _receipt(**scope)
        if receipt:
            if receipt.operation_id != operation or receipt.request_digest != digest:
                raise CompletionError("OPERATION_CONTENT_CONFLICT")
            return _result(receipt)
        if ImportCompletion.objects.filter(operation_id=operation).exists():
            raise CompletionError("OPERATION_CONTENT_CONFLICT")
        state, run = review._scope(revision=revision, **scope)
        if completion_plan.model_trial(state.job_id):
            raise CompletionError("MODEL_TRIAL_ONLY")
        managed_profiles.enabled(state.sharing_domain_id)
        if not storage.verify_worker_source(state.source):
            raise CompletionError("IMPORT_FILE_UNAVAILABLE")
        frozen, profiles = completion_plan.build(state, run, scope["user_id"])
        if frozen["version"] != version:
            if any(row.get("match_status") == "STALE" and row["status"] == "STALE" for row in frozen["rows"]):
                raise CompletionError("STALE_MATCH_CONTEXT")
            raise CompletionError("STALE_REVISION")
        if public_confirmation != (version if frozen["public_changes"] else None):
            raise CompletionError("PUBLIC_CONFIRMATION_REQUIRED")
        saved, images = completion_writes.apply(profiles)
        for profile in saved:
            row = frozen["rows"][profile["ordinal"]]
            profile.update(actions=row["actions"], label=row["label"])
        # Recheck even for jobs consisting exclusively of skips or unchanged profiles.
        _, decision = jobs.authorize(user_id=scope["user_id"], tenant_id=scope["tenant_id"])
        if decision.agreement_id != run.agreement_id:
            raise CompletionError("ACCESS_DENIED")
        payload = dict(job_id=state.job_id, revision=revision, counts=frozen["counts"], public_changes=frozen["public_changes"],
                       contact_settings=frozen["contact_settings"], profiles=saved, version=version)
        receipt = ImportCompletion.objects.create(
            job_id=state.job_id, run=run, actor_id=scope["user_id"], operation_id=operation,
            request_digest=digest, plan=frozen, result=payload)
        completion_taxonomy.apply(frozen, profiles)
        ImportDelivery.objects.create(completion=receipt, ordinal=-1)
        for ordinal, selection in images:
            ImportDelivery.objects.create(completion=receipt, ordinal=ordinal, selection=selection)
        now = timezone.now()
        if ImportJob.objects.filter(pk=state.job_id, workflow_version=2, status="DRAFT").update(
                status="COMPLETED", committed_at=now, updated_at=now) != 1:
            raise CompletionError("STALE_REVISION")
        with connection.cursor() as cursor:
            cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        return _result(receipt)


def deliver(*, ordinal, **scope):
    if type(ordinal) is not int:
        raise CompletionError("INVALID_DELIVERY")
    with _errors(), jobs.boundary():
        receipt = _receipt(**scope)
        if not receipt:
            raise CompletionError("JOB_NOT_FOUND")
        item = receipt.deliveries.select_for_update().filter(ordinal=ordinal).first()
        if not item:
            raise CompletionError("JOB_NOT_FOUND")
        if item.completed_at is not None:
            return _result(receipt)
        if ordinal == -1:
            item.report = dict(receipt.result, rows=receipt.plan["rows"], saved_at=receipt.created_at.isoformat())
        else:
            actor = get_user_model().objects.get(pk=scope["user_id"], is_active=True)
            selection = item.selection
            tenant_id = scope["tenant_id"]
            entity_id = selection.organization_id
            ctx = dict(user_id=actor.pk, tenant_id=tenant_id, sharing_domain_id=selection.organization.sharing_domain_id,
                       entity_type="organization", entity_id=entity_id,
                       assignment_id=selection.organization.image_home.assignment_id)
            with home_access._boundary_locked("complete", actor, tenant_id, entity_id, uuid4(), ctx) as access:
                if access.previous_selection_id != selection.pk:
                    raise CompletionError("STALE_IMAGE")
                publication.complete_organization_image(actor=actor, tenant_id=tenant_id, organization_id=entity_id,
                                                        expected_revision=selection.revision, confirmed=True)
                home_access.record_success(access)
        item.completed_at = timezone.now()
        item.save(update_fields=["completed_at", "report"])
        return _result(receipt)


def report(**scope):
    with jobs.boundary():
        receipt = _receipt(**scope)
        if receipt:
            item = receipt.deliveries.filter(ordinal=-1, completed_at__isnull=False).first()
            if item:
                return item.report
        raise CompletionError("REPORT_PENDING")
