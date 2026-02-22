import secrets
from ..extensions import db
from ..models import Certificate


def create_certificate_for_application(application_id: int) -> Certificate:
    existing = Certificate.query.filter_by(application_id=application_id).first()
    if existing:
        return existing

    code = secrets.token_hex(16)  # 32-char hex
    cert = Certificate(application_id=application_id, certificate_code=code)
    db.session.add(cert)
    db.session.commit()
    return cert
