import re
import os
from datetime import datetime

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ...extensions import db, limiter
from ...models import (
    Application,
    Certificate,
    CertificateRequest,
    ChatbotConversation,
    ChatbotMessage,
    ChatAttachment,
    ChatMessage,
    Engagement,
    Feedback,
    Notification,
    PasswordResetToken,
    Project,
    SMEProfile,
    StudentProfile,
    User,
    WorkflowEvent,
)
from ...services.password_reset import (
    consume_token_and_set_password,
    create_reset_token,
    get_token_row,
    token_is_valid,
)
from ...services.email_service import send_email
from ...services.storage_service import delete_cv

bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
TERMS_VERSION = "2026-03-03"


def _valid_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email))


@bp.get("/login")
def login():
    return render_template("auth/login.html")


@bp.post("/login")
@limiter.limit("10 per minute")
def login_post():
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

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

    # Admin users must use the dedicated admin login at /_control-panel/login.
    if user.role == "admin":
        flash("Invalid email or password", "danger")
        return redirect(url_for("auth.login"))

    login_user(user)

    return redirect(_redirect_by_role(user.role))


@bp.get("/forgot-password")
def forgot_password():
    return render_template("auth/forgot_password.html")


@bp.post("/forgot-password")
@limiter.limit("5 per hour")
def forgot_password_post():
    email = (request.form.get("email") or "").strip().lower()

    # Constant response prevents account enumeration.
    flash("If an account exists for that email, a reset link will be sent.", "info")

    if not _valid_email(email):
        return redirect(url_for("auth.forgot_password"))

    user = User.query.filter_by(email=email).first()
    if not user:
        return redirect(url_for("auth.forgot_password"))

    if getattr(user, "is_banned", False) or not getattr(user, "is_active", True):
        return redirect(url_for("auth.forgot_password"))

    raw = create_reset_token(user=user, created_by_admin_id=None, requester_ip=request.remote_addr or "")
    reset_link = url_for("auth.reset_password", token=raw, _external=True)
    is_prod = os.environ.get("APP_ENV", "development").lower() == "production"
    html = f"""
<p>You requested a password reset for SkillSync.</p>
<p><a href="{reset_link}">Reset your password</a></p>
<p>This link expires soon. If you did not request it, ignore this email.</p>
"""
    if is_prod:
        try:
            send_email(email, "SkillSync password reset", html)
        except Exception:
            current_app.logger.exception("password_reset_email_failed")
    else:
        current_app.logger.info(f"PASSWORD_RESET_LINK for {email}: {reset_link}")
    return redirect(url_for("auth.login"))


@bp.get("/reset-password/<token>")
def reset_password(token: str):
    row = get_token_row(token)
    invalid = not token_is_valid(row)
    return render_template("auth/reset_password.html", token=token, invalid=invalid)


@bp.post("/reset-password/<token>")
@limiter.limit("10 per hour")
def reset_password_post(token: str):
    password = request.form.get("password") or ""
    password2 = request.form.get("password2") or ""

    if len(password) < 8:
        flash("Password must be at least 8 characters.", "warning")
        return redirect(url_for("auth.reset_password", token=token))

    if password != password2:
        flash("Passwords do not match.", "warning")
        return redirect(url_for("auth.reset_password", token=token))

    ok = consume_token_and_set_password(token, password)
    if not ok:
        flash("Reset link is invalid or expired. Please request a new one.", "danger")
        return redirect(url_for("auth.forgot_password"))

    flash("Password updated. Please log in.", "success")
    return redirect(url_for("auth.login"))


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
    terms_accept = request.form.get("terms_accept") == "on"

    if not email or not password or not full_name:
        flash("Name, email and password are required", "danger")
        return redirect(url_for("auth.register_student"))
    if not _valid_email(email):
        flash("Invalid email format", "danger")
        return redirect(url_for("auth.register_student"))
    if len(password) < 8:
        flash("Password must be at least 8 characters", "danger")
        return redirect(url_for("auth.register_student"))
    if not terms_accept:
        flash("You must agree to the Terms and Privacy Policy.", "warning")
        return redirect(url_for("auth.register_student"))

    if User.query.filter_by(email=email).first():
        flash("Email already registered", "warning")
        return redirect(url_for("auth.register_student"))

    user = User(
        email=email,
        role="student",
        name=full_name,
        terms_accepted=True,
        terms_accepted_at=datetime.utcnow(),
        terms_version=TERMS_VERSION,
    )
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
    terms_accept = request.form.get("terms_accept") == "on"

    if not email or not password or not company_name:
        flash("Company name, email and password are required", "danger")
        return redirect(url_for("auth.register_sme"))
    if not _valid_email(email):
        flash("Invalid email format", "danger")
        return redirect(url_for("auth.register_sme"))
    if len(password) < 8:
        flash("Password must be at least 8 characters", "danger")
        return redirect(url_for("auth.register_sme"))
    if not terms_accept:
        flash("You must agree to the Terms and Privacy Policy.", "warning")
        return redirect(url_for("auth.register_sme"))

    if User.query.filter_by(email=email).first():
        flash("Email already registered", "warning")
        return redirect(url_for("auth.register_sme"))

    user = User(
        email=email,
        role="sme",
        name=company_name,
        terms_accepted=True,
        terms_accepted_at=datetime.utcnow(),
        terms_version=TERMS_VERSION,
    )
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

    chatbot_conv_ids = [row.id for row in ChatbotConversation.query.filter_by(user_id=user_id).all()]
    if chatbot_conv_ids:
        ChatbotMessage.query.filter(ChatbotMessage.conversation_id.in_(chatbot_conv_ids)).delete(synchronize_session=False)
        ChatbotConversation.query.filter(ChatbotConversation.id.in_(chatbot_conv_ids)).delete(synchronize_session=False)

    if all_app_ids:
        Feedback.query.filter(Feedback.application_id.in_(all_app_ids)).delete(synchronize_session=False)
        Certificate.query.filter(Certificate.application_id.in_(all_app_ids)).delete(synchronize_session=False)

    if project_ids:
        Application.query.filter(Application.project_id.in_(project_ids)).delete(synchronize_session=False)
        Project.query.filter(Project.id.in_(project_ids)).delete(synchronize_session=False)

    Application.query.filter_by(student_user_id=user_id).delete(synchronize_session=False)
    Notification.query.filter_by(user_id=user_id).delete(synchronize_session=False)
    PasswordResetToken.query.filter_by(user_id=user_id).delete(synchronize_session=False)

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
