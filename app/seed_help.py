from .extensions import db
from .models import HelpArticle


ARTICLES = [
    {
        "slug": "student-jobs",
        "title": "How to use Jobs search",
        "audience": "student",
        "tags": "jobs,search,filters,location,mode,duration,paid",
        "body": (
            "Go to Student > Jobs. Use keyword search for skills or titles. Filter by mode "
            "(remote, hybrid, onsite), location, duration, and paid only. Use sort for Best Match "
            "or Most Recent."
        ),
    },
    {
        "slug": "apply-project",
        "title": "How to apply to a project",
        "audience": "student",
        "tags": "student,apply,projects,applications",
        "body": (
            "Open a project detail page and submit your application message. Your status appears in "
            "Student > Applications. Duplicate applications are blocked."
        ),
    },
    {
        "slug": "sme-post-project",
        "title": "How SMEs post a project",
        "audience": "sme",
        "tags": "sme,projects,post,submit",
        "body": (
            "Go to SME > Projects > New. Fill title, description, skills, mode, duration, and stipend. "
            "Submit for review. Only approved or open projects appear in public browsing."
        ),
    },
    {
        "slug": "engagement-workflow",
        "title": "Engagement workflow and completion",
        "audience": "all",
        "tags": "engagement,workflow,progress,completion",
        "body": (
            "After a student is selected, an engagement starts. Student and SME exchange updates in the "
            "engagement chat. Student submits final work, SME approves completion, then certificate steps continue."
        ),
    },
    {
        "slug": "certificate-verification",
        "title": "Certificates and verification",
        "audience": "all",
        "tags": "certificate,verify,completion",
        "body": (
            "Certificates are available after engagement completion and approval. You can verify a certificate "
            "from the Verify page using its certificate code."
        ),
    },
]


def run_seed():
    for item in ARTICLES:
        existing = HelpArticle.query.filter_by(slug=item["slug"]).first()
        if existing:
            continue
        db.session.add(HelpArticle(**item))
    db.session.commit()

