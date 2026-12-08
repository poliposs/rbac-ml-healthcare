"""The RBAC decorator: enforces the permission matrix on the server.

Usage:
    @bp.get("/patients")
    @permission_required("view_patient")
    def patients(): ...

Design decisions:
- Enforced on the server for every request. Hiding a link in the page is only
  convenience; anyone can type the URL, so the decorator is the real control.
- The role is read from the database record loaded on each request (g.user),
  never from the session cookie, so a stale or tampered session cannot grant
  a role the database does not give.
- Not logged in -> redirect to login. Logged in but not allowed -> 403.
"""
import functools

from flask import abort, g, redirect, url_for

from .access_log import action_for, log_access
from .permissions import has_permission


def permission_required(permission):
    def decorator(view):
        @functools.wraps(view)
        def wrapped_view(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("auth.login"))
            if not has_permission(g.user["role"], permission):
                # A denied attempt is itself a signal, so it is logged.
                log_access(action_for(permission), success=False,
                           failure_reason="permission_denied",
                           patient_id=kwargs.get("patient_id"))
                abort(403)
            return view(*args, **kwargs)
        return wrapped_view
    return decorator