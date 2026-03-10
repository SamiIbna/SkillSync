from __future__ import annotations

from datetime import datetime, timedelta

from flask import current_app

from ..extensions import db
from ..models import AdminAlert, Certificate, CertificateRequest, Engagement, Project


def _utcnow() -> datetime:
    return datetime.utcnow()


def _cfg_int(key: str, default: int) -> int:
    raw = current_app.config.get(key, default)
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


def _cfg_list(key: str, default: list[str]) -> list[str]:
    raw = current_app.config.get(key, default)
    if isinstance(raw, (list, tuple, set)):
        items = [str(x).strip().lower() for x in raw if str(x).strip()]
        return items or default
    if isinstance(raw, str):
        items = [x.strip().lower() for x in raw.split(",") if x.strip()]
        return items or default
    return default


def _upsert_alert(dedupe_key: str, title: str, message: str, link: str = "", severity: str = "info"):
    alert = AdminAlert.query.filter_by(dedupe_key=dedupe_key).first()
    if alert:
        alert.title = title
        alert.message = message
        alert.link = link
        alert.severity = severity
        alert.is_resolved = False
        alert.updated_at = _utcnow()
        return

    db.session.add(
        AdminAlert(
            dedupe_key=dedupe_key,
            title=title,
            message=message,
            link=link,
            severity=severity,
            is_resolved=False,
            created_at=_utcnow(),
            updated_at=_utcnow(),
        )
    )


def _resolve_missing(active_keys: set[str]):
    active_alerts = AdminAlert.query.filter_by(is_resolved=False).all()
    for alert in active_alerts:
        if alert.dedupe_key not in active_keys:
            alert.is_resolved = True
            alert.updated_at = _utcnow()


def run_admin_automations() -> dict:
    keys_this_run: set[str] = set()
    created_or_updated = 0
    admin_prefix = current_app.config.get("ADMIN_PREFIX", "/_control-panel")

    # Workflow-locked status mapping for this project.
    active_statuses = ["selected", "in_progress"]
    submitted_status = "submitted"
    completed_status = "completed"

    pending_hours = _cfg_int("ADMIN_PENDING_PROJECT_HOURS", 24)
    pending_cutoff = _utcnow() - timedelta(hours=pending_hours)
    pending_projects = (
        Project.query.filter(Project.status == "pending")
        .filter(Project.created_at <= pending_cutoff)
        .order_by(Project.created_at.asc())
        .limit(50)
        .all()
    )
    for project in pending_projects:
        key = f"project_pending:{project.id}"
        keys_this_run.add(key)
        _upsert_alert(
            dedupe_key=key,
            title="Project pending moderation",
            message=f"'{project.title}' has been pending for over {pending_hours}h.",
            link=f"{admin_prefix}/projects?status=pending",
            severity="warning",
        )
        created_or_updated += 1

    cert_hours = _cfg_int("ADMIN_CERTREQ_PENDING_HOURS", 24)
    cert_cutoff = _utcnow() - timedelta(hours=cert_hours)
    pending_reqs = (
        CertificateRequest.query.filter_by(status="pending")
        .filter(CertificateRequest.created_at <= cert_cutoff)
        .limit(50)
        .all()
    )
    for req in pending_reqs:
        key = f"certreq_pending:{req.id}"
        keys_this_run.add(key)
        _upsert_alert(
            dedupe_key=key,
            title="Certificate request waiting",
            message=f"Certificate request #{req.id} is pending for over {cert_hours}h.",
            link=f"/engagements/{req.engagement_id}" if req.engagement_id else f"{admin_prefix}/dashboard",
            severity="warning",
        )
        created_or_updated += 1

    # Approved certificate request should eventually produce a certificate row.
    approved_cutoff_hours = _cfg_int("ADMIN_CERT_APPROVED_MISSING_HOURS", 1)
    approved_cutoff = _utcnow() - timedelta(hours=approved_cutoff_hours)
    approved_reqs = (
        CertificateRequest.query.filter_by(status="approved")
        .filter(CertificateRequest.created_at <= approved_cutoff)
        .limit(100)
        .all()
    )
    for req in approved_reqs:
        engagement = req.engagement or (Engagement.query.get(req.engagement_id) if req.engagement_id else None)
        application_id = engagement.application_id if engagement else None
        if not application_id:
            key = f"cert_missing_app_ref:{req.id}"
            keys_this_run.add(key)
            _upsert_alert(
                dedupe_key=key,
                title="Certificate request mapping issue",
                message=f"Request #{req.id} is approved but has no engagement/application reference.",
                link=f"/engagements/{req.engagement_id}" if req.engagement_id else f"{admin_prefix}/dashboard",
                severity="danger",
            )
            created_or_updated += 1
            continue

        cert = Certificate.query.filter_by(application_id=application_id).first()
        if cert:
            continue

        key = f"cert_missing_for_approved_req:{req.id}"
        keys_this_run.add(key)
        _upsert_alert(
            dedupe_key=key,
            title="Certificate missing",
            message=(
                f"Request #{req.id} is approved but no certificate exists for application #{application_id}."
            ),
            link=f"/engagements/{req.engagement_id}" if req.engagement_id else f"{admin_prefix}/dashboard",
            severity="danger",
        )
        created_or_updated += 1

    stale_days = _cfg_int("ADMIN_ENGAGEMENT_STALE_DAYS", 3)
    stale_cutoff = _utcnow() - timedelta(days=stale_days)
    activity_field = "last_activity_at" if hasattr(Engagement, "last_activity_at") else "updated_at"
    stale_engagements = (
        Engagement.query.filter(Engagement.status.in_(active_statuses))
        .filter(getattr(Engagement, activity_field) <= stale_cutoff)
        .limit(50)
        .all()
    )
    for engagement in stale_engagements:
        key = f"engagement_stale:{engagement.id}"
        keys_this_run.add(key)
        _upsert_alert(
            dedupe_key=key,
            title="Engagement looks stuck",
            message=f"Engagement #{engagement.id} has had no activity for {stale_days}+ days.",
            link=f"/engagements/{engagement.id}",
            severity="warning",
        )
        created_or_updated += 1

    wait_hours = _cfg_int("ADMIN_SUBMITTED_WAIT_HOURS", 48)
    wait_cutoff = _utcnow() - timedelta(hours=wait_hours)
    waiting_approval = (
        Engagement.query.filter(Engagement.status == submitted_status)
        .filter(getattr(Engagement, activity_field) <= wait_cutoff)
        .limit(50)
        .all()
    )
    for engagement in waiting_approval:
        key = f"engagement_waiting_approval:{engagement.id}"
        keys_this_run.add(key)
        _upsert_alert(
            dedupe_key=key,
            title="Approval overdue",
            message=f"Engagement #{engagement.id} is submitted and waiting approval for {wait_hours}+ hours.",
            link=f"/engagements/{engagement.id}",
            severity="danger",
        )
        created_or_updated += 1

    # Keeps completed status explicit in workflow map for future rule additions.
    _ = completed_status

    _resolve_missing(keys_this_run)
    db.session.commit()

    return {
        "alerts_active": AdminAlert.query.filter_by(is_resolved=False).count(),
        "alerts_created_or_updated": created_or_updated,
        "keys_this_run": len(keys_this_run),
    }
