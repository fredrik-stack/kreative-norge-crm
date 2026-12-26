from __future__ import annotations

import csv
import io
from django.core.files.base import ContentFile


def build_error_report_content(import_job) -> str:
    from crm.tenant_access import require_tenant_operation
    from crm.permissions import WRITE_ROLES
    require_tenant_operation(import_job.tenant_id, WRITE_ROLES)
    return render_issues(import_job.rows.order_by("row_number"))


def render_issues(rows) -> str:
    def cell(value):
        text = str(value)
        return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["row_number", "row_status", "proposed_action", "validation_errors", "warnings"])
    for row in rows:
        if not row.validation_errors_json and not row.warnings_json:
            continue
        writer.writerow(
            [
                row.row_number,
                row.row_status,
                row.proposed_action,
                cell(" | ".join(map(str, row.validation_errors_json))),
                cell(" | ".join(map(str, row.warnings_json))),
            ]
        )
    return buffer.getvalue()


def save_error_report(import_job) -> None:
    from crm.tenant_access import require_tenant_operation
    from crm.permissions import WRITE_ROLES
    require_tenant_operation(import_job.tenant_id, WRITE_ROLES)
    content = build_error_report_content(import_job)
    filename = f"import-job-{import_job.id}-error-report.csv"
    import_job.error_report_file.save(filename, ContentFile(content.encode("utf-8")), save=False)
    import_job.save(update_fields=["error_report_file", "updated_at"])
