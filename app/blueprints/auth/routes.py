import re
import time

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ...extensions import db, limiter
from ...models import (
    Application,
    Certificate,
    CertificateRequest,
    ChatAttachment,
    ChatMessage,
    Engagement,
    Feedback,
    Notification,
    Project,
    SMEProfile,
    StudentProfile,
    User,
    WorkflowEvent,
)
from ...services.storage_service import delete_cv

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email))


def _unlock_admin_session():
    session["admin_unlocked"] = True
    session["admin_unlocked_at"] = time.time()


@bp.get("/login")
def login():
    return render_template("auth/login.html")


@bp.post("/login")
@limiter.limit("10 per minute")
def login_post():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    admin_key = (request.form.get("admin_key") or "").strip()

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        flash("Invalid email or password", "danger")
        return redirect(url_for("auth.login"))
    if getattr(user, "is_banned", False):
        flash("Your account has been suspended. Contact support.", "danger")
        return redirect(url_for("auth.login"))
    if not user.is_active:
        flash("Your account is inactive. Please contact admin.", "warning")
        return redirect(url_for("auth.login"))

    if user.role == "admin" and current_app.config.get("ADMIN_REQUIRE_KEY", False):
        configured_key = current_app.config.get("ADMIN_KEY", "").strip()
        if not configured_key or admin_key != configured_key:
            flash("Admin key is required for admin access.", "danger")
            return redirect(url_for("auth.login"))

    login_user(user)

    if user.role == "admin":
        _unlock_admin_session()

    return redirect(_redirect_by_role(user.role))


@bp.get("/logout")
@login_required
def logout():
    logout_user()
    session.pop("admin_unlocked", None)
    session.pop("admin_unlocked_at", None)
    return redirect(url_for("main.home"))


@bp.get("/register-student")
@bp.get("/register/student")
def register_student():
    return render_template("auth/register_student.html")


@bp.post("/register-student")
@bp.post("/register/student")
@limiter.limit("5 per minute")
def register_student_post():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    full_name = (request.form.get("full_name") or request.form.get("name") or "").strip()

    if not email or not password or not full_name:
        flash("Name, email and password are required", "danger")
        return redirect(url_for("auth.register_student"))
    if not _valid_email(email):
        flash("Invalid email format", "danger")
        return redirect(url_for("auth.register_student"))
    if len(password) < 8:
        flash("Password must be at least 8 characters", "danger")
        return redirect(url_for("auth.register_student"))

    if User.query.filter_by(email=email).first():
        flash("Email already registered", "warning")
        return redirect(url_for("auth.register_student"))

    user = User(email=email, role="student", name=full_name)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    profile = StudentProfile(user_id=user.id, full_name=full_name)
    db.session.add(profile)
    db.session.commit()

    login_user(user)
    return redirect(url_for("student.dashboard"))


@bp.get("/register-sme")
@bp.get("/register/sme")
def register_sme():
    return render_template("auth/register_sme.html")


@bp.post("/register-sme")
@bp.post("/register/sme")
@limiter.limit("5 per minute")
def register_sme_post():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    company_name = (request.form.get("company_name") or request.form.get("name") or "").strip()

    if not email or not password or not company_name:
        flash("Company name, email and password are required", "danger")
        return redirect(url_for("auth.register_sme"))
    if not _valid_email(email):
        flash("Invalid email format", "danger")
        return redirect(url_for("auth.register_sme"))
    if len(password) < 8:
        flash("Password must be at least 8 characters", "danger")
        return redirect(url_for("auth.register_sme"))

    if User.query.filter_by(email=email).first():
        flash("Email already registered", "warning")
        return redirect(url_for("auth.register_sme"))

    user = User(email=email, role="sme", name=company_name)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    profile = SMEProfile(user_id=user.id, company_name=company_name)
    db.session.add(profile)
    db.session.commit()

    login_user(user)
    return redirect(url_for("sme.dashboard"))


@bp.post("/account/delete")
@login_required
@limiter.limit("2 per hour")
def delete_account():
    password = request.form.get("password", "")
    if not current_user.check_password(password):
        flash("Password is incorrect", "danger")
        return redirect(url_for("main.home"))

    if current_user.role == "admin":
        flash("Admin deletion is disabled from self-service. Contact system owner.", "warning")
        return redirect(url_for("main.home"))

    user_id = current_user.id

    student_profile = StudentProfile.query.filter_by(user_id=user_id).first()
    if student_profile and student_profile.cv_filename:
        delete_cv(student_profile.cv_filename)

    project_ids = [row.id for row in Project.query.filter_by(sme_user_id=user_id).all()]
    student_app_ids = [row.id for row in Application.query.filter_by(student_user_id=user_id).all()]

    if project_ids:
        project_app_ids = [row.id for row in Application.query.filter(Application.project_id.in_(project_ids)).all()]
        all_app_ids = set(student_app_ids + project_app_ids)
    else:
        all_app_ids = set(student_app_ids)

    engagement_ids = [row.id for row in Engagement.query.filter((Engagement.student_id == user_id) | (Engagement.sme_id == user_id)).all()]
    if all_app_ids:
        app_engagement_ids = [
            row.id
            for row in Engagement.query.filter(Engagement.application_id.in_(list(all_app_ids))).all()
        ]
        engagement_ids = list(set(engagement_ids + app_engagement_ids))

    if engagement_ids:
        msg_ids = [
            row.id for row in ChatMessage.query.filter(ChatMessage.engagement_id.in_(engagement_ids)).all()
        ]
        if msg_ids:
            ChatAttachment.query.filter(ChatAttachment.message_id.in_(msg_ids)).delete(synchronize_session=False)
            ChatMessage.query.filter(ChatMessage.id.in_(msg_ids)).delete(synchronize_session=False)

        WorkflowEvent.query.filter(WorkflowEvent.engagement_id.in_(engagement_ids)).delete(synchronize_session=False)
        CertificateRequest.query.filter(CertificateRequest.engagement_id.in_(engagement_ids)).delete(synchronize_session=False)
        Engagement.query.filter(Engagement.id.in_(engagement_ids)).delete(synchronize_session=False)

    own_msg_ids = [row.id for row in ChatMessage.query.filter_by(sender_id=user_id).all()]
    if own_msg_ids:
        ChatAttachment.query.filter(ChatAttachment.message_id.in_(own_msg_ids)).delete(synchronize_session=False)
        ChatMessage.query.filter(ChatMessage.id.in_(own_msg_ids)).delete(synchronize_session=False)

    if all_app_ids:
        Feedback.query.filter(Feedback.application_id.in_(all_app_ids)).delete(synchronize_session=False)
        Certificate.query.filter(Certificate.application_id.in_(all_app_ids)).delete(synchronize_session=False)

    if project_ids:
        Application.query.filter(Application.project_id.in_(project_ids)).delete(synchronize_session=False)
        Project.query.filter(Project.id.in_(project_ids)).delete(synchronize_session=False)

    Application.query.filter_by(student_user_id=user_id).delete(synchronize_session=False)
    Notification.query.filter_by(user_id=user_id).delete(synchronize_session=False)

    StudentProfile.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    SMEProfile.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    User.query.filter_by(id=user_id).delete(synchronize_session=False)

    db.session.commit()
    logout_user()
    session.pop("admin_unlocked", None)
    session.pop("admin_unlocked_at", None)
    flash("Your account and related data were deleted.", "success")
    return redirect(url_for("main.home"))


def _redirect_by_role(role: str):
    if role == "sme":
        return url_for("sme.dashboard")
    if role == "admin":
        return url_for("admin.dashboard")
    return url_for("student.dashboard")
