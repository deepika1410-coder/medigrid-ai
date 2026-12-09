from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session

from ..models import Notification


def create_notification(
    db: Session,
    hospital_id: int,
    category: str,
    severity: str,
    title: str,
    message: str,
    related_entity_type: Optional[str] = None,
    related_entity_id: Optional[int] = None,
    user_id: Optional[int] = None,
    deduplicate_hours: int = 12,
) -> Notification:
    """Create a notification, optionally avoiding identical unread duplicates within `deduplicate_hours`."""
    if deduplicate_hours > 0:
        cutoff = datetime.utcnow() - timedelta(hours=deduplicate_hours)
        existing = (
            db.query(Notification)
            .filter(
                Notification.hospital_id == hospital_id,
                Notification.category == category,
                Notification.title == title,
                Notification.is_read == False,  # noqa: E712
                Notification.created_at >= cutoff,
            )
            .first()
        )
        if existing:
            existing.message = message
            existing.severity = severity
            db.flush()
            return existing

    notif = Notification(
        hospital_id=hospital_id,
        user_id=user_id,
        category=category,
        severity=severity,
        title=title,
        message=message,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
    )
    db.add(notif)
    db.flush()
    return notif
