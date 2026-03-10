import re
from datetime import date

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ...extensions import db
from ...models import Application, Certificate, NewsletterSubscriber, Notification, Project, User

bp = Blueprint("main", __name__)
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@bp.get("/health")
def health():
    return {"ok": True}, 200


@bp.get("/")
def home():
    projects = [
        {
            "title": "Market Research for Eco-Friendly Packaging",
            "category": "Marketing",
            "duration": "7-14 days",
            "remote": True,
            "match": 87,
            "tags": ["Research", "Excel", "Insights"],
        },
        {
            "title": "Python Script for Data Migration",
            "category": "Development",
            "duration": "3-7 days",
            "remote": True,
            "match": 76,
            "tags": ["Python", "ETL", "CSV"],
        },
        {
            "title": "UI Audit for Mobile App",
            "category": "Design",
            "duration": "7-14 days",
            "remote": True,
            "match": 82,
            "tags": ["UI", "UX", "Figma"],
        },
        {
            "title": "SEO Competitor Snapshot",
            "category": "Marketing",
            "duration": "3-7 days",
            "remote": True,
            "match": 71,
            "tags": ["SEO", "GSC", "Keywords"],
        },
        {
            "title": "GDPR Checklist Review",
            "category": "Legal",
            "duration": "7-14 days",
            "remote": True,
            "match": 64,
            "tags": ["GDPR", "Docs", "Review"],
        },
        {
            "title": "Simple KPI Dashboard in Sheets",
            "category": "Data",
            "duration": "3-7 days",
            "remote": True,
            "match": 79,
            "tags": ["Sheets", "Charts", "KPIs"],
        },
    ]

    metrics = [
        {"label": "Micro-internships completed", "value": 0},
        {"label": "Avg. time-to-apply (minutes)", "value": 0},
        {"label": "SME repeat posting rate (%)", "value": 0},
    ]

    testimonials = [
        {
            "name": "Aisha J.",
            "role": "Student",
            "text": "SkillSync helped me build a real portfolio project in two weeks and get structured feedback.",
        },
        {
            "name": "Ben R.",
            "role": "SME Founder",
            "text": "Clear deliverables, fast turnaround, and a simple way to evaluate applicants.",
        },
    ]

    faqs = [
        {"q": "Is it remote?", "a": "Most tasks are remote. SMEs can specify location if needed."},
        {
            "q": "How does matching work?",
            "a": "We compare your skills to project requirements and rank tasks by similarity and fit.",
        },
        {
            "q": "Do students get certificates?",
            "a": "Yes-after completion and feedback, SkillSync issues a certificate of completion.",
        },
    ]

    return render_template(
        "home.html",
        projects=projects,
        metrics=metrics,
        testimonials=testimonials,
        faqs=faqs,
    )


@bp.get("/start")
def start():
    role = (request.args.get("role") or "student").strip().lower()
    if role not in {"student", "sme"}:
        role = "student"

    if current_user.is_authenticated:
        if role == "student" and current_user.role == "student":
            return redirect(url_for("student.dashboard"))
        if role == "sme" and current_user.role == "sme":
            return redirect(url_for("sme.dashboard"))
        return render_template("start.html", role=role, wrong_role=True)

    return render_template("start.html", role=role, wrong_role=False)


@bp.get("/projects")
def public_projects():
    q = request.args.get("q", "").strip()
    page = request.args.get("page", default=1, type=int)

    query = Project.query.filter(Project.status.in_(["open", "approved"]))
    if q:
        like = f"%{q}%"
        query = query.filter(Project.title.ilike(like) | Project.description.ilike(like))

    pagination = query.order_by(Project.created_at.desc()).paginate(
        page=page,
        per_page=current_app.config.get("PER_PAGE", 10),
        error_out=False,
    )
    return render_template("main/projects_public.html", projects=pagination.items, q=q, pagination=pagination)


@bp.get("/projects/<int:project_id>")
def public_project_detail(project_id: int):
    project = Project.query.get_or_404(project_id)
    if project.status not in {"open", "approved"}:
        if not current_user.is_authenticated:
            abort(404)
        if current_user.role == "admin":
            return render_template("main/project_public_detail.html", project=project)
        if current_user.role == "sme" and project.sme_user_id == current_user.id:
            return render_template("main/project_public_detail.html", project=project)
        abort(404)
    return render_template("main/project_public_detail.html", project=project)


@bp.get("/how-it-works")
def how_it_works():
    return render_template("main/how_it_works.html")


@bp.get("/about")
def about():
    return render_template("main/about.html")


@bp.get("/faq")
def faq():
    return render_template("main/faq.html")


@bp.get("/contact")
def contact():
    return render_template("main/contact.html")


@bp.get("/privacy")
def privacy():
    return render_template("main/privacy.html")


@bp.get("/terms")
def terms():
    return render_template("main/terms.html")


@bp.get("/notifications")
@login_required
def notifications():
    items = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).all()
    return render_template("main/notifications.html", notifications=items)


@bp.post("/notifications/<int:notif_id>/read")
@login_required
def mark_notification_read(notif_id: int):
    item = Notification.query.get_or_404(notif_id)
    if item.user_id != current_user.id:
        return ("Forbidden", 403)
    item.is_read = True
    db.session.commit()
    return ("OK", 200)


@bp.post("/newsletter/subscribe")
def newsletter_subscribe():
    email = (request.form.get("email") or "").strip().lower()
    if not EMAIL_RE.match(email):
        flash("Please enter a valid email.", "warning")
        return redirect(request.referrer or url_for("main.home"))

    existing = NewsletterSubscriber.query.filter_by(email=email).first()
    if existing:
        flash("You are already subscribed.", "info")
        return redirect(request.referrer or url_for("main.home"))

    db.session.add(NewsletterSubscriber(email=email))
    db.session.commit()
    flash("Subscribed! We will keep you updated.", "success")
    return redirect(url_for("main.newsletter_thanks"))


@bp.get("/newsletter/thanks")
def newsletter_thanks():
    return render_template("newsletter/thanks.html")


@bp.route("/verify", methods=["GET", "POST"])
def verify_form():
    if request.method == "POST":
        certificate_id = (request.form.get("certificate_id") or "").strip()
        if certificate_id:
            return redirect(url_for("main.verify_certificate", certificate_id=certificate_id))
    return render_template("verify_form.html")


@bp.get("/verify/<string:certificate_id>")
def verify_certificate(certificate_id: str):
    cert = Certificate.query.filter_by(certificate_code=certificate_id).first()
    if cert is None:
        return (
            render_template(
                "verify_certificate.html",
                status="not_found",
                certificate_id=certificate_id,
                cert=None,
                details={},
            ),
            404,
        )

    app_item = Application.query.get(cert.application_id)
    project = app_item.project if app_item else None
    student = User.query.get(app_item.student_user_id) if app_item else None
    sme = User.query.get(project.sme_user_id) if project else None

    details = {
        "student_name": (student.name or student.email) if student else "-",
        "project_title": project.title if project else "-",
        "sme_name": (sme.name or sme.email) if sme else "-",
        "category": project.mode if project else "",
        "duration": project.duration if project else "",
        "rating": "",
    }

    status = "revoked" if cert.is_revoked else "valid"
    return (
        render_template(
            "verify_certificate.html",
            status=status,
            certificate_id=certificate_id,
            cert=cert,
            details=details,
        ),
        200,
    )


@bp.get("/certificate/demo")
def certificate_demo():
    certificate_id = "SS-2026-000173"
    return render_template(
        "certificate.html",
        certificate_id=certificate_id,
        issued_date=date.today().strftime("%d %b %Y"),
        issued_year=str(date.today().year),
        student_name="Sami Ibna Zia",
        student_role="Micro-Intern",
        project_title="Market Research for Eco-Friendly Packaging",
        duration="10 days",
        category="Marketing",
        rating="4.8",
        skills="Research, Excel, Presentation",
        sme_name="GreenLeaf Packaging Ltd",
        sme_sign_name="A. Rahman",
        sme_sign_title="Founder / SME Supervisor",
        platform_sign_name="SkillSync Admin",
        platform_sign_title="Platform Administrator",
        verify_url=url_for("main.verify_certificate", certificate_id=certificate_id, _external=True),
    )
