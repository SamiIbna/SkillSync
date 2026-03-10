import hashlib
import secrets
from datetime import datetime, timedelta

from flask import current_app

from ..extensions import db
from ..models import PasswordResetToken, User


def _utcnow():
    return datetime.utcnow()


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def create_reset_token(user: User, created_by_admin_id, requester_ip: str) -> str:
    minutes = int(current_app.config.get("PASSWORD_RESET_TTL_MINUTES", 30))
    raw = secrets.token_urlsafe(32)

    row = PasswordResetToken(
        user_id=user.id,
        token_hash=_sha256(raw),
        created_at=_utcnow(),
        expires_at=_utcnow() + timedelta(minutes=minutes),
        used_at=None,
        created_by_admin=bool(created_by_admin_id),
        created_by_admin_id=created_by_admin_id,
        requester_ip=(requester_ip or "")[:64],
    )
    db.session.add(row)
    db.session.commit()
    return raw


def get_token_row(raw_token: str):
    h = _sha256(raw_token)
    return PasswordResetToken.query.filter_by(token_hash=h).first()


def token_is_valid(row: PasswordResetToken) -> bool:
    if not row:
        return False
    if row.used_at is not None:
        return False
    if row.expires_at < _utcnow():
        return False
    return True


def consume_token_and_set_password(raw_token: str, new_password: str) -> bool:
    row = get_token_row(raw_token)
    if not token_is_valid(row):
        return False

    user = db.session.get(User, row.user_id)
    if not user:
        return False

    user.set_password(new_password)
    row.used_at = _utcnow()
    db.session.commit()
    return True
