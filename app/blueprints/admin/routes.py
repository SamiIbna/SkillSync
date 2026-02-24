import time
from datetime import datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user

from ...extensions import db
from ...models import Application, Certificate, Project, Setting, User
from ...utils.auth import admin_required

bp = Blueprint("admin", __name__, template_folder="templates")


def _admin_header_key_valid() -> bool:
    configured_key = current_app.config.get("ADMIN_KEY", "").strip()
    if not configured_key:
        return False
    provided = (request.headers.get("X-ADMIN-KEY") or "").strip()
    return provided == configured_key


def _admin_session_unlocked() -> bool:
    if not session.get("admin_unlocked"):
        return False

    ttl = int(current_app.config.get("ADMIN_SESSION_TTL_SECONDS", 900))
    unlocked_at = session.get("admin_unlocked_at", 0)
    try:
        unlocked_at = float(unlocked_at)
    except (TypeError, ValueError):
        return False

    if time.time() - unlocked_at > ttl:
        session.pop("admin_unlocked", None)
        session.pop("admin_unlocked_at", None)
        return False

    return True


def _unlock_admin_session():
    session["admin_unlocked"] = True
    session["admin_unlocked_at"] = time.time()


@bp.before_request
def admin_gate():
    # Keep admin paths undiscoverable for non-admin users.
    allowed_ips = current_app.config.get("ADMIN_ALLOWED_IPS", set())
    if allowed_ips and request.remote_addr not in allowed_ips:
        abort(404)

    if not current_user.is_authenticated:
        abort(404)

    if current_user.role != "admin" or getattr(current_user, "is_banned", False):
        abort(404)

    if not current_app.config.get("ADMIN_REQUIRE_KEY", False):
        return

    if _admin_session_unlocked():
        return

    if _admin_header_key_valid():
        _unlock_admin_session()
        return

    abort(403)


@bp.get("/")
@admin_required
def dashboard_root():
    return redirect(url_for("admin.dashboard"))


@bp.get("/dashboard")
@admin_required
def dashboard():
    total_users = User.query.count()
    total_projects = Project.query.count()
    pending_projects = Project.query.filter_by(status="pending").count()
    approved_projects = Project.query.filter(Project.status.in_(["open", "approved"])).count()
    rejected_projects = Project.query.filter(Project.status.in_(["rejected", "closed"])).count()
    banned_users = User.query.filter_by(is_banned=True).count()

    setting = db.session.get(Setting, "ai_matching_enabled")
    ai_enabled = (setting.value.lower() == "true") if setting else False

    recent_certs = Certificate.query.order_by(Certificate.issued_at.desc()).limit(8).all()
    cert_rows = []
    for cert in recent_certs:
        app_item = Application.query.get(cert.application_id)
        project = app_item.project if app_item else None
        student = User.query.get(app_item.student_user_id) if app_item else None
        cert_rows.append(
            {
                "id": cert.id,
                "code": cert.certificate_code,
                "issued_at": cert.issued_at,
                "student": (student.name or student.email) if student else "-",
                "project": project.title if project else "-",
                "status": "Revoked" if cert.is_revoked else "Valid",
            }
        )

    return render_template(
        "admin/dashboard.html",
        total_users=total_users,
        total_projects=total_projects,
        pending_projects=pending_projects,
        approved_projects=approved_projects,
        rejected_projects=rejected_projects,
        banned_users=banned_users,
        ai_enabled=ai_enabled,
        cert_rows=cert_rows,
    )


@bp.get("/users")
@admin_required
def users():
    q = request.args.get("q", "").strip().lower()
    page = request.args.get("page", default=1, type=int)

    query = User.query
    if q:
        query = query.filter(User.email.ilike(f"%{q}%") | User.name.ilike(f"%{q}%"))

    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page,
        per_page=current_app.config.get("PER_PAGE", 10),
        error_out=False,
    )
    return render_template("admin/users.html", users=pagination.items, q=q, pagination=pagination)


@bp.get("/users/<int:user_id>/edit")
@admin_required
def edit_user(user_id: int):
    user = User.query.get_or_404(user_id)
    return render_template("admin/user_edit.html", user=user)


@bp.post("/users/<int:user_id>/edit")
@admin_required
def edit_user_post(user_id: int):
    user = User.query.get_or_404(user_id)
    user.name = (request.form.get("name") or "").strip()[:120]
    user.email = (request.form.get("email") or "").strip().lower()[:255]
    role = (request.form.get("role") or user.role).strip().lower()
    if role in {"student", "sme", "admin"}:
        user.role = role
    user.is_active = request.form.get("is_active") == "on"
    user.is_banned = request.form.get("is_banned") == "on"
    db.session.commit()
    flash("User details updated.", "success")
    return redirect(url_for("admin.users"))


@bp.post("/users/<int:user_id>/ban")
@admin_required
def ban_user(user_id: int):
    user = User.query.get_or_404(user_id)
    if user.role == "admin":
        flash("You cannot ban an admin.", "warning")
        return redirect(url_for("admin.users"))

    user.is_banned = True
    user.is_active = False
    db.session.commit()
    flash(f"Banned: {user.email}", "success")
    return redirect(url_for("admin.users"))


@bp.post("/users/<int:user_id>/unban")
@admin_required
def unban_user(user_id: int):
    user = User.query.get_or_404(user_id)
    user.is_banned = False
    user.is_active = True
    db.session.commit()
    flash(f"Unbanned: {user.email}", "success")
    return redirect(url_for("admin.users"))


@bp.post("/users/<int:user_id>/toggle-active")
@admin_required
def toggle_active(user_id: int):
    if user_id == current_user.id:
        flash("You cannot deactivate your own account.", "warning")
        return redirect(url_for("admin.users"))

    user = User.query.get_or_404(user_id)
    user.is_active = not user.is_active
    db.session.commit()
    flash("User status updated.", "success")
    return redirect(url_for("admin.users"))


@bp.post("/users/<int:user_id>/promote")
@bp.post("/users/<int:user_id>/make-admin")
@admin_required
def promote(user_id: int):
    user = User.query.get_or_404(user_id)
    if user.role == "admin":
        flash("User is already an admin.", "info")
        return redirect(url_for("admin.users"))

    user.role = "admin"
    db.session.commit()
    flash(f"Promoted to admin: {user.email}", "success")
    return redirect(url_for("admin.users"))


@bp.get("/projects")
@admin_required
def projects():
    status = request.args.get("status", "pending").strip().lower()
    page = request.args.get("page", default=1, type=int)

    query = Project.query
    if status == "pending":
        query = query.filter_by(status="pending")
    elif status == "approved":
        query = query.filter(Project.status.in_(["open", "approved"]))
    elif status == "rejected":
        query = query.filter(Project.status.in_(["rejected", "closed"]))
    else:
        status = "pending"
        query = query.filter_by(status="pending")

    pagination = query.order_by(Project.created_at.desc()).paginate(
        page=page,
        per_page=current_app.config.get("PER_PAGE", 10),
        error_out=False,
    )

    return render_template("admin/projects.html", projects=pagination.items, pagination=pagination, status=status)


@bp.post("/projects/<int:project_id>/approve")
@admin_required
def approve_project(project_id: int):
    project = Project.query.get_or_404(project_id)
    project.status = "approved"
    db.session.commit()
    flash("Project approved.", "success")
    return redirect(url_for("admin.projects", status="pending"))


@bp.post("/projects/<int:project_id>/reject")
@admin_required
def reject_project(project_id: int):
    project = Project.query.get_or_404(project_id)
    project.status = "rejected"
    db.session.commit()
    flash("Project rejected.", "warning")
    return redirect(url_for("admin.projects", status="pending"))


@bp.post("/projects/<int:project_id>/close")
@admin_required
def close_project(project_id: int):
    project = Project.query.get_or_404(project_id)
    project.status = "rejected"
    db.session.commit()
    flash("Project closed.", "success")
    return redirect(url_for("admin.projects", status="pending"))


@bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings():
    setting = db.session.get(Setting, "ai_matching_enabled")
    ai_enabled = (setting.value.lower() == "true") if setting else False

    if request.method == "POST":
        new_val = request.form.get("ai_matching_enabled") == "on"
        if setting is None:
            setting = Setting(key="ai_matching_enabled", value="true" if new_val else "false")
            db.session.add(setting)
        else:
            setting.value = "true" if new_val else "false"
        db.session.commit()
        flash("Settings updated.", "success")
        return redirect(url_for("admin.settings"))

    return render_template("admin/settings.html", ai_enabled=ai_enabled)


@bp.post("/certificates/<int:certificate_id>/revoke")
@admin_required
def revoke_certificate(certificate_id: int):
    cert = Certificate.query.get_or_404(certificate_id)
    cert.is_revoked = True
    cert.revoked_reason = (request.form.get("reason") or "Administrative action").strip()[:255]
    cert.revoked_at = datetime.utcnow()
    db.session.commit()
    flash("Certificate revoked.", "warning")
    return redirect(url_for("admin.dashboard"))


@bp.post("/certificates/<int:certificate_id>/unrevoke")
@admin_required
def unrevoke_certificate(certificate_id: int):
    cert = Certificate.query.get_or_404(certificate_id)
    cert.is_revoked = False
    cert.revoked_reason = None
    cert.revoked_at = None
    db.session.commit()
    flash("Certificate restored.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.get("/demo-create-cert")
@admin_required
def demo_create_cert():
    existing = Certificate.query.filter_by(certificate_code="SS-2026-000173").first()
    if existing:
        return f"Already exists: /verify/{existing.certificate_code}"

    app_item = Application.query.order_by(Application.created_at.desc()).first()
    if not app_item:
        return "No application exists yet. Create one application first, then retry."

    cert = Certificate(application_id=app_item.id, certificate_code="SS-2026-000173")
    db.session.add(cert)
    db.session.commit()
    return f"Created: /verify/{cert.certificate_code}"
