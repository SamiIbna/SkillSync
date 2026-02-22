from ..extensions import db
from ..models import Notification


def notify(user_id: int, message: str, link: str = ""):
    n = Notification(user_id=user_id, message=message, link=link, is_read=False)
    db.session.add(n)
    db.session.commit()
