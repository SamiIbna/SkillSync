import os
from datetime import datetime

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename

from ...ai.lmstudio import chat
from ...decorators import role_required
from ...extensions import db, limiter
from ...models import Application, Certificate, Engagement, Notification, Project, Setting, StudentProfile, User
from ...services.ai_service import extract_skills_from_cv
from ...services.matching_service import match_score
from ...services.storage_service import cv_download_response, save_cv

bp = Blueprint("student", __name__)

ALLOWED_EXT = {"pdf"}
PDF_SIGNATURE = b"%PDF"


def _safe_text(value: str, max_len: int = 2000) -> str:
    return (value or "").strip()[:max_len]


@bp.get("/")
def student_root():
    if not current_user.is_authenticated:
        return redirect(url_for("main.start", role="student"))
    if current_user.role != "student":
        return redirect(url_for("main.start", role="student"))
    return redirect(url_for("student.dashboard"))


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


def _pdf_is_valid(file_storage) -> tuple[bool, str]:
    head = file_storage.stream.read(4)
    file_storage.stream.seek(0)
    if head != PDF_SIGNATURE:
        return False, "Only valid PDF files are allowed"

    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)

    max_size = current_app.config.get("CV_MAX_FILE_BYTES", 2 * 1024 * 1024)
    if size > max_size:
        return False, f"File too large (max {max_size // (1024 * 1024)}MB)"
    return True, ""


@bp.get("/dashboard")
@login_required
@role_required("student")
def dashboard():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    projects = Project.query.filter(Project.status.in_(["open", "approved"])).order_by(Project.created_at.desc()).limit(10).all()
    setting = db.session.get(Setting, "ai_matching_enabled")
    ai_enabled = (setting.value.lower() == "true") if setting else True
    scored = []
    for project in projects:
        if ai_enabled:
            score, common = match_score(profile.skills if profile else "", project.required_skills)
        else:
            score, common = (0, [])
        scored.append((project, score, common))
    scored.sort(key=lambda x: x[1], reverse=True)
    return render_template("student/dashboard.html", profile=profile, scored_projects=scored[:5], ai_enabled=ai_enabled)


@bp.get("/profile")
@login_required
@role_required("student")
def profile_view():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    retention_days = current_app.config.get("CV_RETENTION_DAYS", 180)
    return render_template("student/profile_view.html", profile=profile, retention_days=retention_days)


@bp.get("/profile/edit")
@login_required
@role_required("student")
def profile_edit():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    return render_template("student/profile_edit.html", profile=profile)


@bp.post("/profile/edit")
@login_required
@role_required("student")
def profile_edit_post():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    if not profile:
        abort(400)

    profile.bio = _safe_text(request.form.get("bio", ""), 3000)
    profile.skills = _safe_text(request.form.get("skills", ""), 1000)
    profile.cv_text = _safe_text(request.form.get("cv_text", ""), 20000)
    db.session.commit()

    flash("Profile updated.", "success")
    return redirect(url_for("student.profile_view"))


@bp.post("/profile/upload-cv")
@login_required
@role_required("student")
@limiter.limit("8 per hour")
def upload_cv():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    if not profile:
        abort(400)

    if "cv_file" not in request.files:
        flash("No file selected.", "warning")
        return redirect(url_for("student.profile_view"))

    file = request.files["cv_file"]
    if file.filename == "":
        flash("No file selected.", "warning")
        return redirect(url_for("student.profile_view"))

    if not allowed_file(file.filename):
        flash("Only PDF files are allowed.", "danger")
        return redirect(url_for("student.profile_view"))

    valid, reason = _pdf_is_valid(file)
    if not valid:
        flash(reason, "danger")
        return redirect(url_for("student.profile_view"))

    filename = secure_filename(file.filename)
    object_name = f"{current_user.id}_{int(datetime.utcnow().timestamp())}_{filename}"
    storage_ref = save_cv(file, object_name)

    profile.cv_filename = storage_ref
    profile.cv_uploaded_at = datetime.utcnow()
    db.session.commit()

    flash("CV uploaded securely.", "success")
    return redirect(url_for("student.profile_view"))


@bp.get("/profile/cv")
@login_required
@role_required("student")
def download_cv():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    if not profile or not profile.cv_filename:
        abort(404)

    filename = f"cv_{current_user.id}.pdf"
    return cv_download_response(profile.cv_filename, filename)


@bp.post("/profile/extract-skills")
@login_required
@role_required("student")
@limiter.limit("12 per hour")
def extract_skills():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    if not profile:
        abort(400)
    setting = db.session.get(Setting, "ai_matching_enabled")
    ai_enabled = (setting.value.lower() == "true") if setting else True
    if not ai_enabled:
        flash("AI features are currently disabled by admin.", "warning")
        return redirect(url_for("student.profile_view"))

    if not profile.cv_text.strip():
        flash("Please paste CV text first, then try AI extraction.", "warning")
        return redirect(url_for("student.profile_view"))

    try:
        skills = extract_skills_from_cv(profile.cv_text)
        if not skills:
            flash("AI returned no skills. You can add skills manually.", "warning")
            return redirect(url_for("student.profile_view"))
        profile.skills = ", ".join(skills)
        db.session.commit()
        flash("Skills extracted and saved. You can edit them if needed.", "success")
    except Exception:
        flash("AI service is unavailable. Showing manual workflow fallback.", "danger")

    return redirect(url_for("student.profile_view"))


@bp.get("/projects")
@login_required
@role_required("student")
def projects():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    q = request.args.get("q", "").strip().lower()
    mode = request.args.get("mode", "").strip().lower()
    page = request.args.get("page", default=1, type=int)

    query = Project.query.filter(Project.status.in_(["open", "approved"]))
    if q:
        query = query.filter(Project.title.ilike(f"%{q}%") | Project.description.ilike(f"%{q}%"))
    if mode in {"remote", "onsite", "hybrid"}:
        query = query.filter_by(mode=mode)

    pagination = query.order_by(Project.created_at.desc()).paginate(
        page=page,
        per_page=current_app.config.get("PER_PAGE", 10),
        error_out=False,
    )

    setting = db.session.get(Setting, "ai_matching_enabled")
    ai_enabled = (setting.value.lower() == "true") if setting else True
    scored = []
    for project in pagination.items:
        if ai_enabled:
            score, common = match_score(profile.skills if profile else "", project.required_skills)
        else:
            score, common = (0, [])
        scored.append((project, score, common))
    return render_template(
        "student/projects.html",
        profile=profile,
        scored_projects=scored,
        q=q,
        mode=mode,
        pagination=pagination,
        ai_enabled=ai_enabled,
    )


@bp.get("/jobs")
@login_required
@role_required("student")
def jobs():
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()

    q = (request.args.get("q") or "").strip()
    mode = (request.args.get("mode") or "").strip().lower()
    location = (request.args.get("location") or "").strip()
    duration = (request.args.get("duration") or "").strip()
    paid_only = (request.args.get("paid") or "").strip() == "1"
    sort = (request.args.get("sort") or "match").strip().lower()

    query = Project.query.filter(Project.status.in_(["open", "approved"]))
    if q:
        like = f"%{q}%"
        query = query.filter(
            Project.title.ilike(like) | Project.description.ilike(like) | Project.required_skills.ilike(like)
        )

    if mode in {"remote", "hybrid", "onsite"}:
        query = query.filter(Project.mode == mode)

    if location:
        query = query.filter(Project.location.ilike(f"%{location}%"))

    if duration:
        query = query.filter(Project.duration.ilike(f"%{duration}%"))

    if paid_only:
        query = query.filter(func.length(func.trim(Project.stipend)) > 0)

    projects = query.order_by(Project.created_at.desc()).all()

    setting = db.session.get(Setting, "ai_matching_enabled")
    ai_enabled = (setting.value.lower() == "true") if setting else True

    scored = []
    for p in projects:
        if ai_enabled and profile:
            score, common = match_score(profile.skills or "", p.required_skills or "")
        else:
            score, common = (0, [])
        scored.append((p, score, common))

    if sort == "recent":
        scored.sort(key=lambda x: x[0].created_at or 0, reverse=True)
    else:
        scored.sort(key=lambda x: x[1], reverse=True)

    suggested = scored[:5] if ai_enabled and profile else []

    return render_template(
        "student/jobs.html",
        profile=profile,
        scored_projects=scored,
        suggested=suggested,
        ai_enabled=ai_enabled,
        filters={
            "q": q,
            "mode": mode,
            "location": location,
            "duration": duration,
            "paid": "1" if paid_only else "",
            "sort": sort,
        },
    )


@bp.get("/projects/<int:project_id>")
@login_required
@role_required("student")
def project_detail(project_id: int):
    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    project = Project.query.get_or_404(project_id)
    existing = Application.query.filter_by(project_id=project.id, student_user_id=current_user.id).first()
    if project.status not in {"open", "approved"} and existing is None:
        abort(404)
    setting = db.session.get(Setting, "ai_matching_enabled")
    ai_enabled = (setting.value.lower() == "true") if setting else True
    if ai_enabled:
        score, common = match_score(profile.skills if profile else "", project.required_skills)
    else:
        score, common = (0, [])
    return render_template(
        "student/project_detail.html",
        project=project,
        existing=existing,
        score=score,
        common=common,
        ai_enabled=ai_enabled,
    )


@bp.post("/projects/<int:project_id>/apply")
@login_required
@role_required("student")
@limiter.limit("20 per hour")
def apply(project_id: int):
    project = Project.query.get_or_404(project_id)
    if project.status not in {"open", "approved"}:
        flash("This project is closed.", "warning")
        return redirect(url_for("student.projects"))

    existing = Application.query.filter_by(project_id=project.id, student_user_id=current_user.id).first()
    if existing:
        flash("You already applied to this project.", "warning")
        return redirect(url_for("main.public_projects"))

    message = _safe_text(request.form.get("message", ""), 2000)
    app_item = Application(project_id=project.id, student_user_id=current_user.id, message=message, status="submitted")
    db.session.add(app_item)
    db.session.add(Notification(user_id=project.sme_user_id, message=f"New application for '{project.title}'"))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("You already applied to this project.", "warning")
        return redirect(url_for("student.applications"))

    flash("Application submitted!", "success")
    return redirect(url_for("student.applications"))


@bp.get("/applications")
@login_required
@role_required("student")
def applications():
    apps = Application.query.filter_by(student_user_id=current_user.id).order_by(Application.created_at.desc()).all()
    engagements = {a.id: Engagement.query.filter_by(application_id=a.id).first() for a in apps}
    return render_template("student/applications.html", applications=apps, apps=apps, engagements=engagements)


@bp.get("/notifications")
@login_required
@role_required("student")
def notifications():
    notes = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    return render_template("student/notifications.html", notes=notes)


@bp.get("/certificate/<int:application_id>")
@login_required
@role_required("student")
def certificate(application_id: int):
    app_item = Application.query.get_or_404(application_id)
    if app_item.student_user_id != current_user.id:
        abort(403)

    cert = Certificate.query.filter_by(application_id=app_item.id).first()
    if not cert:
        flash("Certificate not yet issued. It will appear after completion.", "warning")
        return redirect(url_for("student.applications"))

    if cert.is_revoked:
        flash("This certificate has been revoked by admin.", "warning")
        return redirect(url_for("student.applications"))

    profile = StudentProfile.query.filter_by(user_id=current_user.id).first()
    project = app_item.project
    student_name = (profile.full_name if profile and profile.full_name else current_user.name) or current_user.email
    skills = (profile.skills if profile and profile.skills else project.required_skills) or "N/A"
    sme_user = User.query.get(project.sme_user_id)
    sme_name = (sme_user.name or sme_user.email) if sme_user else "SME Partner"

    return render_template(
        "certificate.html",
        certificate_id=cert.certificate_code,
        issued_date=cert.issued_at.strftime("%d %b %Y"),
        issued_year=str(cert.issued_at.year),
        student_name=student_name,
        student_role="Micro-Intern",
        project_title=project.title,
        duration=project.duration or "N/A",
        category=project.mode or "N/A",
        rating="5.0" if app_item.status == "completed" else "N/A",
        skills=skills,
        sme_name=sme_name,
        sme_sign_name="SME Supervisor",
        sme_sign_title="Project Supervisor",
        platform_sign_name="SkillSync Admin",
        platform_sign_title="Platform Administrator",
        verify_url=url_for("main.verify_certificate", certificate_id=cert.certificate_code, _external=True),
    )


@bp.get("/ai/skills")
@login_required
@role_required("student")
def ai_skills():
    return render_template("student/ai_skills.html")


@bp.post("/ai/skills")
@login_required
@role_required("student")
@limiter.limit("10 per minute")
def ai_skills_post():
    text = _safe_text(request.form.get("cv_text", ""), 20000)
    setting = db.session.get(Setting, "ai_matching_enabled")
    ai_enabled = (setting.value.lower() == "true") if setting else True
    if not ai_enabled:
        flash("AI features are currently disabled by admin.", "warning")
        return render_template("student/ai_skills.html", output="", cv_text=text)
    if not text:
        flash("Please paste CV text first.", "warning")
        return render_template("student/ai_skills.html", output="", cv_text=text)

    try:
        out = chat(text)
    except Exception:
        out = "- Python\n- Flask\n- SQL\n- HTML/CSS\n- Git\n\n(AI server not available - showing sample output)"
    return render_template("student/ai_skills.html", output=out, cv_text=text)




