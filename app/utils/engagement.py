from flask import abort
from flask_login import current_user

from ..models import Engagement


def can_access_engagement(engagement: Engagement) -> bool:
    if not current_user.is_authenticated:
        return False
    if getattr(current_user, "role", "") == "admin":
        return True
    return current_user.id in {engagement.sme_id, engagement.student_id}


def require_engagement_access(engagement: Engagement):
    if not can_access_engagement(engagement):
        abort(403)
