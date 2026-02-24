from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ...decorators import role_required
from ...extensions import db
from ...models import Application, Engagement, Feedback, Notification, Project, SMEProfile, User, WorkflowEvent

bp = Blueprint("sme", __name__)
ALLOWED_PROJECT_MODES = {"remote", "hybrid", "onsite"}


def _safe_text(value: str, max_len: int = 2000) -> str:
    return (value or "").strip()[:max_len]


@bp.get("/")
def sme_root():
    if not current_user.is_authenticated:
        return redirect(url_for("main.start", role="sme"))
    if current_user.role != "sme":
        return redirect(url_for("main.start", role="sme"))
    return redirect(url_for("sme.dashboard"))


@bp.get("/dashboard")
@login_required
@role_required("sme")
def dashboard():
    projects = Project.query.filter_by(sme_user_id=current_user.id).order_by(Project.created_at.desc()).limit(5).all()
    pending = (
        Application.query.join(Project, Application.project_id == Project.id)
        .filter(Project.sme_user_id == current_user.id, Application.status.in_(["submitted", "pending"]))
        .count()
    )
    return render_template("sme/dashboard.html", projects=projects, pending_count=pending)


@bp.get("/profile")
@login_required
@role_required("sme")
def profile_view():
    profile = SMEProfile.query.filter_by(user_id=current_user.id).first()
    return render_template("sme/profile_view.html", profile=profile)


@bp.get("/profile/edit")
@login_required
@role_required("sme")
def profile_edit():
    profile = SMEProfile.query.filter_by(user_id=current_user.id).first()
    return render_template("sme/profile_edit.html", profile=profile)


@bp.post("/profile/edit")
@login_required
@role_required("sme")
def profile_edit_post():
    profile = SMEProfile.query.filter_by(user_id=current_user.id).first()
    if not profile:
        abort(400)

    profile.company_name = _safe_text(request.form.get("company_name", ""), 120)
    profile.company_description = _safe_text(request.form.get("company_description", ""), 3000)
    profile.description = profile.company_description
    profile.website = _safe_text(request.form.get("website", ""), 255)
    db.session.commit()

    flash("Company profile updated.", "success")
    return redirect(url_for("sme.profile_view"))


@bp.get("/projects")
@login_required
@role_required("sme")
def projects():
    page = request.args.get("page", default=1, type=int)
    pagination = Project.query.filter_by(sme_user_id=current_user.id).order_by(Project.created_at.desc()).paginate(
        page=page,
        per_page=current_app.config.get("PER_PAGE", 10),
        error_out=False,
    )
    return render_template("sme/projects.html", projects=pagination.items, pagination=pagination)


@bp.get("/projects/new")
@login_required
@role_required("sme")
def project_new():
    return render_template("sme/project_form.html", project=None)


@bp.post("/projects/new")
@login_required
@role_required("sme")
def project_new_post():
    title = _safe_text(request.form.get("title", ""), 150)
    description = _safe_text(request.form.get("description", ""), 5000)
    skills = _safe_text(request.form.get("required_skills", ""), 1000)
    if not title or not description:
        flash("Title and description are required", "danger")
        return redirect(url_for("sme.project_new"))

    mode = (request.form.get("mode") or "remote").strip().lower()
    if mode not in ALLOWED_PROJECT_MODES:
        mode = "remote"

    project = Project(
        sme_user_id=current_user.id,
        title=title,
        description=description,
        required_skills=skills,
        mode=mode,
        location=_safe_text(request.form.get("location", ""), 120),
        duration=_safe_text(request.form.get("duration", ""), 120),
        stipend=_safe_text(request.form.get("stipend", ""), 120),
        status="pending",
    )
    db.session.add(project)
    db.session.commit()
    flash("Project created!", "success")
    return redirect(url_for("sme.dashboard"))


@bp.get("/projects/<int:project_id>/edit")
@login_required
@role_required("sme")
def project_edit(project_id: int):
    project = Project.query.get_or_404(project_id)
    if project.sme_user_id != current_user.id:
        abort(403)
    return render_template("sme/project_form.html", project=project)


@bp.post("/projects/<int:project_id>/edit")
@login_required
@role_required("sme")
def project_edit_post(project_id: int):
    project = Project.query.get_or_404(project_id)
    if project.sme_user_id != current_user.id:
        abort(403)

    project.title = _safe_text(request.form.get("title", ""), 150)
    project.description = _safe_text(request.form.get("description", ""), 5000)
    project.required_skills = _safe_text(request.form.get("required_skills", ""), 1000)
    mode = (request.form.get("mode") or "remote").strip().lower()
    if mode not in ALLOWED_PROJECT_MODES:
        mode = "remote"
    project.mode = mode
    project.location = _safe_text(request.form.get("location", ""), 120)
    project.duration = _safe_text(request.form.get("duration", ""), 120)
    project.stipend = _safe_text(request.form.get("stipend", ""), 120)
    db.session.commit()

    flash("Project updated.", "success")
    return redirect(url_for("sme.projects"))


@bp.post("/projects/<int:project_id>/submit")
@login_required
@role_required("sme")
def project_submit(project_id: int):
    project = Project.query.get_or_404(project_id)
    if project.sme_user_id != current_user.id:
        abort(403)

    # Legacy data may still have "open", so allow one-way submit back to pending.
    if project.status not in {"draft", "rejected", "open"}:
        flash("Project cannot be submitted from its current status.", "warning")
        return redirect(url_for("sme.projects"))

    project.status = "pending"
    db.session.commit()
    flash("Submitted for admin review.", "success")
    return redirect(url_for("sme.projects"))


@bp.get("/projects/<int:project_id>/applicants")
@login_required
@role_required("sme")
def applicants(project_id: int):
    project = Project.query.get_or_404(project_id)
    if project.sme_user_id != current_user.id:
        flash("Not allowed", "danger")
        return redirect(url_for("sme.dashboard"))

    page = request.args.get("page", default=1, type=int)
    pagination = Application.query.filter_by(project_id=project.id).order_by(Application.created_at.desc()).paginate(
        page=page,
        per_page=current_app.config.get("PER_PAGE", 10),
        error_out=False,
    )

    apps = pagination.items
    students = {a.student_user_id: User.query.get(a.student_user_id) for a in apps}
    engagements = {a.id: Engagement.query.filter_by(application_id=a.id).first() for a in apps}
    return render_template(
        "sme/applicants.html",
        project=project,
        applications=apps,
        apps=apps,
        students=students,
        engagements=engagements,
        pagination=pagination,
    )


@bp.post("/applications/<int:application_id>/status")
@login_required
@role_required("sme")
def update_application_status(application_id: int):
    app_item = Application.query.get_or_404(application_id)
    project = Project.query.get_or_404(app_item.project_id)
    if project.sme_user_id != current_user.id:
        flash("Not allowed", "danger")
        return redirect(url_for("sme.dashboard"))

    new_status = request.form.get("status")
    allowed = {"shortlisted", "rejected", "accepted"}
    if new_status not in allowed:
        flash("Invalid status", "danger")
        return redirect(url_for("sme.applicants", project_id=project.id))

    app_item.status = new_status
    db.session.add(
        Notification(
            user_id=app_item.student_user_id,
            message=f"Your application for '{project.title}' is now: {new_status}",
        )
    )

    if new_status == "accepted":
        engagement = Engagement.query.filter_by(application_id=app_item.id).first()
        if engagement is None:
            engagement = Engagement(
                application_id=app_item.id,
                project_id=project.id,
                sme_id=current_user.id,
                student_id=app_item.student_user_id,
                status="selected",
                progress=5,
            )
            db.session.add(engagement)
            db.session.flush()
            db.session.add(
                WorkflowEvent(
                    engagement_id=engagement.id,
                    actor_id=current_user.id,
                    from_status=None,
                    to_status="selected",
                    note="Student selected",
                )
            )
            db.session.add(
                Notification(
                    user_id=app_item.student_user_id,
                    message=f"You were selected for '{project.title}'.",
                    link=url_for("engagement.view", engagement_id=engagement.id),
                )
            )

    db.session.commit()

    flash("Status updated", "success")
    return redirect(url_for("sme.applicants", project_id=project.id))


@bp.get("/feedback/<int:application_id>")
@login_required
@role_required("sme")
def feedback_form(application_id: int):
    app_item = Application.query.get_or_404(application_id)
    if app_item.project.sme_user_id != current_user.id:
        abort(403)
    feedback = Feedback.query.filter_by(application_id=app_item.id).first()
    return render_template("sme/feedback_form.html", application=app_item, feedback=feedback)


@bp.post("/feedback/<int:application_id>")
@login_required
@role_required("sme")
def feedback_post(application_id: int):
    app_item = Application.query.get_or_404(application_id)
    if app_item.project.sme_user_id != current_user.id:
        abort(403)

    feedback = Feedback.query.filter_by(application_id=app_item.id).first()
    if not feedback:
        feedback = Feedback(application_id=app_item.id)
        db.session.add(feedback)

    feedback.strengths = _safe_text(request.form.get("strengths", ""), 3000)
    feedback.improvements = _safe_text(request.form.get("improvements", ""), 3000)
    feedback.outcome = _safe_text(request.form.get("outcome", ""), 3000)
    db.session.commit()

    flash("Feedback saved.", "success")
    return redirect(url_for("sme.applicants", project_id=app_item.project.id))
