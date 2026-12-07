"""Stub pages, one per permission, so RBAC can be demonstrated and tested.
Real patient and alert pages replace these in later steps."""
from flask import Blueprint, render_template

from .rbac import permission_required

bp = Blueprint("main", __name__)


@bp.get("/patients")
@permission_required("view_patient")
def patients():
    return render_template("stub.html", title="Patient records",
                           message="Clinical area: doctors and nurses only.")


@bp.get("/patients/export")
@permission_required("export_patient")
def export_patients():
    return render_template("stub.html", title="Export patient data",
                           message="Doctors only. Exports are watched closely.")


@bp.get("/admin/audit")
@permission_required("view_audit_logs")
def audit_logs():
    return render_template("stub.html", title="Audit logs",
                           message="Administrators only.")


@bp.get("/admin/alerts")
@permission_required("view_alerts")
def alerts():
    return render_template("stub.html", title="Security alerts",
                           message="Administrators only. Real alerts arrive on Tuesday.")