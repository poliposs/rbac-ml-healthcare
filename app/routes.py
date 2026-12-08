"""Pages. Patient pages log every record view and then run the detection rule;
the audit page shows the log and the alerts page shows what detection raised."""
from flask import Blueprint, abort, g, render_template

from .access_log import log_access
from .db import get_db
from .detection import check_high_volume_access
from .rbac import permission_required

bp = Blueprint("main", __name__)


def _patient_from_row(row):
    # The *_enc columns hold plain text as bytes for now. Encryption is a
    # post-review task; when added, decrypt here and nowhere else.
    return {
        "id": row["id"],
        "name": row["name_enc"].decode("utf-8"),
        "dob": row["dob_enc"].decode("utf-8"),
        "diagnosis": row["diagnosis_enc"].decode("utf-8"),
        "department": row["department"],
    }


@bp.get("/patients")
@permission_required("view_patient")
def patients():
    # Browsing the list is not logged; opening a record is (see patient_detail).
    rows = get_db().execute(
        "SELECT p.*, d.name AS department FROM patients p"
        " JOIN departments d ON d.id = p.department_id ORDER BY p.id"
    ).fetchall()
    return render_template("patients.html", patients=[_patient_from_row(r) for r in rows])


@bp.get("/patients/<int:patient_id>")
@permission_required("view_patient")
def patient_detail(patient_id):
    row = get_db().execute(
        "SELECT p.*, d.name AS department FROM patients p"
        " JOIN departments d ON d.id = p.department_id WHERE p.id = ?",
        (patient_id,),
    ).fetchone()
    if row is None:
        log_access("view", success=False, failure_reason="not_found")
        abort(404)
    log_access("view", patient_id=patient_id)
    check_high_volume_access(get_db(), g.user["id"])   # detection runs after logging
    return render_template("patient.html", patient=_patient_from_row(row))


@bp.get("/patients/export")
@permission_required("export_patient")
def export_patients():
    log_access("export")
    return render_template("stub.html", title="Export patient data",
                           message="Doctors only. Exports are logged and watched closely.")


@bp.get("/admin/audit")
@permission_required("view_audit_logs")
def audit_logs():
    log_access("view_audit")
    rows = get_db().execute(
        "SELECT a.timestamp, u.username, a.role, a.action, a.patient_id,"
        " a.success, a.failure_reason"
        " FROM access_logs a JOIN users u ON u.id = a.user_id"
        " ORDER BY a.id DESC LIMIT 50"
    ).fetchall()
    return render_template("audit.html", rows=rows)


@bp.get("/admin/alerts")
@permission_required("view_alerts")
def alerts():
    log_access("view_audit")
    rows = get_db().execute(
        "SELECT a.created_at, u.username, u.role, a.rule, a.detail, a.status"
        " FROM alerts a JOIN users u ON u.id = a.user_id"
        " ORDER BY a.id DESC LIMIT 50"
    ).fetchall()
    return render_template("alerts.html", rows=rows)