import hmac
import time
from datetime import datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_user, logout_user

from ...extensions import db
from ...models import AdminAlert, Application, Certificate, Project, Setting, User
from ...services.admin_automation import run_admin_automations
from ...services.password_reset import create_reset_token
from ...utils.auth import admin_required

bp = Blueprint("admin", __name__, template_folder="templates")


@bp.get("/login")
def admin_login():
    return render_template("admin/login.html")


@bp.post("/login")
def admin_login_post():
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""

    user = User.query.filter_by(email=email).first()
    if not user or user.role != "admin" or not user.check_password(password):
        flash("Invalid credentials", "danger")
        return redirect(url_for("admin.admin_login"))
    if getattr(user, "is_banned", False):
        flash("Admin account is suspended.", "danger")
        return redirect(url_for("admin.admin_login"))
    if not user.is_active:
        flash("Admin account is inactive.", "warning")
        return redirect(url_for("admin.admin_login"))

    if current_app.config.get("ADMIN_REQUIRE_KEY", False):
        submitted_key = (request.form.get("admin_key") or "").strip()
        expected_key = current_app.config.get("ADMIN_KEY", "")
        if not expected_key or not hmac.compare_digest(submitted_key, expected_key):
            flash("Invalid credentials", "danger")
            return redirect(url_for("admin.admin_login"))

    login_user(user)
    session["admin_unlocked"] = True
    session["admin_unlocked_at"] = int(time.time())
    return redirect(url_for("admin.dashboard"))


@bp.before_request
def admin_gate():
    if request.endpoint in {"admin.admin_login", "admin.admin_login_post"}:
        return

    # Keep admin paths undiscoverable for non-admin users.
    allowed_ips = current_app.config.get("ADMIN_ALLOWED_IPS", set())
    if allowed_ips and request.remote_addr not in allowed_ips:
        abort(404)

    if not current_user.is_authenticated:
        return redirect(url_for("admin.admin_login"))

    if current_user.role != "admin" or getattr(current_user, "is_banned", False):
        abort(404)

    if current_app.config.get("ADMIN_REQUIRE_KEY", False):
        unlocked_at = session.get("admin_unlocked_at")
        ttl_seconds = int(current_app.config.get("ADMIN_SESSION_TTL_SECONDS", 900))
        try:
            unlocked_age = int(time.time()) - int(unlocked_at)
        except (TypeError, ValueError):
            unlocked_age = ttl_seconds + 1

        if session.get("admin_unlocked") is not True or unlocked_age > ttl_seconds:
            session.pop("admin_unlocked", None)
            session.pop("admin_unlocked_at", None)
            logout_user()
            flash("Admin session expired. Please log in again.", "warning")
            return redirect(url_for("admin.admin_login"))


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

    severity_rank = {"danger": 0, "warning": 1, "info": 2}
    alerts = (
        AdminAlert.query.filter_by(is_resolved=False)
        .order_by(AdminAlert.created_at.asc())
        .limit(50)
        .all()
    )
    alerts = sorted(alerts, key=lambda a: (severity_rank.get((a.severity or "").lower(), 3), a.created_at))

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
        alerts=alerts[:20],
    )


@bp.post("/alerts/<int:alert_id>/resolve")
@admin_required
def resolve_alert(alert_id: int):
    alert = AdminAlert.query.get_or_404(alert_id)
    alert.is_resolved = True
    alert.updated_at = datetime.utcnow()
    db.session.commit()
    flash("Alert resolved.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/automations/run")
@admin_required
def run_automations():
    summary = run_admin_automations()
    flash(f"Automation run complete. Active alerts: {summary['alerts_active']}", "success")
    return redirect(url_for("admin.dashboard"))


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


@bp.post("/users/<int:user_id>/reset-password-link")
@admin_required
def admin_generate_reset_link(user_id: int):
    user = User.query.get_or_404(user_id)

    raw = create_reset_token(
        user=user,
        created_by_admin_id=current_user.id,
        requester_ip=request.remote_addr or "",
    )
    reset_link = url_for("auth.reset_password", token=raw, _external=True)
    return render_template("admin/reset_link.html", user=user, reset_link=reset_link)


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

