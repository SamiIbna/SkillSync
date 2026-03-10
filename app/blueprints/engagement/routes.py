import os
import uuid
from datetime import datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from ...extensions import db
from ...models import CertificateRequest, ChatAttachment, ChatMessage, Engagement, WorkflowEvent
from ...services.certificate_service import create_certificate_for_application
from ...utils.engagement import require_engagement_access

bp = Blueprint("engagement", __name__)


def _safe_text(value: str, max_len: int = 2000) -> str:
    return (value or "").strip()[:max_len]


def _is_admin() -> bool:
    return getattr(current_user, "role", "") == "admin"


def _allowed_chat_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config.get("CHAT_ALLOWED_EXTENSIONS", set())


def _add_event(engagement_id: int, from_status: str | None, to_status: str, note: str):
    db.session.add(
        WorkflowEvent(
            engagement_id=engagement_id,
            actor_id=current_user.id,
            from_status=from_status,
            to_status=to_status,
            note=note[:255],
        )
    )


@bp.get("/attachments/<int:attachment_id>")
@login_required
def download_attachment(attachment_id: int):
    attachment = ChatAttachment.query.get_or_404(attachment_id)
    message = ChatMessage.query.get_or_404(attachment.message_id)
    engagement = Engagement.query.get_or_404(message.engagement_id)
    require_engagement_access(engagement)

    private_root = current_app.config["PRIVATE_UPLOAD_DIR"]
    folder = os.path.join(private_root, str(engagement.id))
    return send_from_directory(
        folder,
        attachment.stored_name,
        as_attachment=True,
        download_name=attachment.original_name,
    )


@bp.get("/<int:engagement_id>")
@login_required
def view(engagement_id: int):
    engagement = Engagement.query.get_or_404(engagement_id)
    require_engagement_access(engagement)
    messages = ChatMessage.query.filter_by(engagement_id=engagement.id).order_by(ChatMessage.created_at.asc()).all()
    events = WorkflowEvent.query.filter_by(engagement_id=engagement.id).order_by(WorkflowEvent.created_at.asc()).all()
    return render_template("engagement/view.html", engagement=engagement, messages=messages, events=events)


@bp.post("/<int:engagement_id>/message")
@login_required
def message(engagement_id: int):
    engagement = Engagement.query.get_or_404(engagement_id)
    require_engagement_access(engagement)

    text = _safe_text(request.form.get("message", ""), 3000)
    if not text:
        flash("Message cannot be empty.", "warning")
        return redirect(url_for("engagement.view", engagement_id=engagement_id))

    db.session.add(ChatMessage(engagement_id=engagement.id, sender_id=current_user.id, message=text))
    db.session.commit()
    return redirect(url_for("engagement.view", engagement_id=engagement_id))


@bp.post("/<int:engagement_id>/upload")
@login_required
def upload(engagement_id: int):
    engagement = Engagement.query.get_or_404(engagement_id)
    require_engagement_access(engagement)

    file = request.files.get("file")
    text = _safe_text(request.form.get("message", ""), 3000)
    if not file or not file.filename:
        flash("Please choose a file.", "warning")
        return redirect(url_for("engagement.view", engagement_id=engagement_id))
    if not _allowed_chat_file(file.filename):
        flash("File type not allowed.", "danger")
        return redirect(url_for("engagement.view", engagement_id=engagement_id))

    max_upload = int(current_app.config.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))
    file.stream.seek(0, os.SEEK_END)
    size_bytes = file.stream.tell()
    file.stream.seek(0)
    if size_bytes > max_upload:
        flash("File too large (max 5MB).", "danger")
        return redirect(url_for("engagement.view", engagement_id=engagement_id))

    original = secure_filename(file.filename)
    unique = f"{uuid.uuid4().hex}_{original}"

    upload_root = current_app.config["PRIVATE_UPLOAD_DIR"]
    folder = os.path.join(upload_root, str(engagement.id))
    os.makedirs(folder, exist_ok=True)
    save_path = os.path.join(folder, unique)
    file.save(save_path)

    msg = ChatMessage(
        engagement_id=engagement.id,
        sender_id=current_user.id,
        message=text if text else None,
    )
    db.session.add(msg)
    db.session.flush()

    attachment = ChatAttachment(
        message_id=msg.id,
        original_name=original,
        stored_name=unique,
        file_url="",
        mime_type=file.mimetype,
        size_bytes=os.path.getsize(save_path),
    )
    db.session.add(attachment)
    db.session.flush()
    attachment.file_url = url_for("engagement.download_attachment", attachment_id=attachment.id)
    db.session.commit()
    return redirect(url_for("engagement.view", engagement_id=engagement_id))


@bp.post("/<int:engagement_id>/progress")
@login_required
def progress(engagement_id: int):
    engagement = Engagement.query.get_or_404(engagement_id)
    require_engagement_access(engagement)
    if current_user.id != engagement.student_id and not _is_admin():
        abort(403)

    new_progress = request.form.get("progress", type=int)
    if new_progress is None:
        new_progress = engagement.progress
    new_progress = max(0, min(100, new_progress))

    old_status = engagement.status
    engagement.progress = new_progress
    if engagement.status == "selected" and new_progress > 0:
        engagement.status = "in_progress"
    if engagement.status != old_status:
        _add_event(engagement.id, old_status, engagement.status, f"Progress updated to {new_progress}%")
    db.session.commit()
    return redirect(url_for("engagement.view", engagement_id=engagement_id))


@bp.post("/<int:engagement_id>/submit")
@login_required
def submit(engagement_id: int):
    engagement = Engagement.query.get_or_404(engagement_id)
    require_engagement_access(engagement)
    if current_user.id != engagement.student_id and not _is_admin():
        abort(403)

    final_url = _safe_text(request.form.get("final_submission_url", ""), 500)
    final_note = _safe_text(request.form.get("final_submission_note", ""), 3000)
    if not final_url:
        flash("Please provide a submission link.", "warning")
        return redirect(url_for("engagement.view", engagement_id=engagement_id))

    old_status = engagement.status
    engagement.final_submission_url = final_url
    engagement.final_submission_note = final_note
    engagement.submitted_at = datetime.utcnow()
    engagement.status = "submitted"
    engagement.progress = max(engagement.progress, 95)
    _add_event(engagement.id, old_status, engagement.status, "Final deliverable submitted")
    db.session.commit()
    return redirect(url_for("engagement.view", engagement_id=engagement_id))


@bp.post("/<int:engagement_id>/approve")
@login_required
def approve(engagement_id: int):
    engagement = Engagement.query.get_or_404(engagement_id)
    require_engagement_access(engagement)
    if current_user.id != engagement.sme_id and not _is_admin():
        abort(403)
    if engagement.status != "submitted":
        flash("Project must be submitted before approval.", "warning")
        return redirect(url_for("engagement.view", engagement_id=engagement_id))

    old_status = engagement.status
    engagement.status = "completed"
    engagement.progress = 100
    engagement.approved_at = datetime.utcnow()
    engagement.application.status = "completed"
    _add_event(engagement.id, old_status, engagement.status, "Work approved by SME")
    db.session.commit()
    flash("Work approved and marked completed.", "success")
    return redirect(url_for("engagement.view", engagement_id=engagement_id))


@bp.post("/<int:engagement_id>/certificate-request")
@login_required
def certificate_request(engagement_id: int):
    engagement = Engagement.query.get_or_404(engagement_id)
    require_engagement_access(engagement)
    if current_user.id != engagement.student_id and not _is_admin():
        abort(403)
    if engagement.status != "completed":
        flash("Certificate is available only after completion.", "warning")
        return redirect(url_for("engagement.view", engagement_id=engagement_id))

    req = CertificateRequest.query.filter_by(engagement_id=engagement.id).first()
    if req is None:
        req = CertificateRequest(engagement_id=engagement.id, student_id=engagement.student_id, status="approved")
        db.session.add(req)
    else:
        req.status = "approved"

    create_certificate_for_application(engagement.application_id)
    db.session.commit()
    flash("Certificate issued successfully.", "success")
    return redirect(url_for("student.certificate", application_id=engagement.application_id))
