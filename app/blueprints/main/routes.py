from flask import Blueprint, current_app, render_template, request
from flask_login import current_user, login_required

from ...extensions import db
from ...models import Notification, Project

bp = Blueprint("main", __name__)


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


@bp.get("/student")
def student_dashboard_preview():
    return render_template("student_dashboard.html")


@bp.get("/sme")
def sme_dashboard_preview():
    return render_template("sme_dashboard.html")


@bp.get("/projects")
def public_projects():
    q = request.args.get("q", "").strip()
    page = request.args.get("page", default=1, type=int)

    query = Project.query.filter_by(status="open")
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
