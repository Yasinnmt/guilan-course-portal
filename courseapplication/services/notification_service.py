"""Bilingual In-App Notification service for students and faculty."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import func, select, update

from courseapplication.extensions import db
from courseapplication.models import STATUS_ENROLLED, Enrollment, Notification


def notify_user(
    *,
    user_id: int,
    title_key: str,
    body_key: str,
    params: dict[str, Any] | None = None,
    link_url: str | None = None,
    commit: bool = False,
) -> Notification:
    """Create a bilingual notification for a single user."""
    notif = Notification(
        user_id=user_id,
        title_key=title_key,
        body_key=body_key,
        params_json=json.dumps(params or {}, ensure_ascii=False),
        link_url=link_url,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    return notif


def notify_course_students(
    *,
    course_id: int,
    title_key: str,
    body_key: str,
    params: dict[str, Any] | None = None,
    link_url: str | None = None,
    commit: bool = False,
) -> int:
    """Broadcast a notification to all actively enrolled students in a course."""
    student_ids = list(
        db.session.execute(
            select(Enrollment.student_id).where(
                Enrollment.course_id == course_id,
                Enrollment.status == STATUS_ENROLLED,
            )
        ).scalars().all()
    )
    payload = json.dumps(params or {}, ensure_ascii=False)
    for sid in student_ids:
        db.session.add(
            Notification(
                user_id=sid,
                title_key=title_key,
                body_key=body_key,
                params_json=payload,
                link_url=link_url,
            )
        )
    if commit:
        db.session.commit()
    return len(student_ids)


def get_unread_count(user_id: int) -> int:
    """Count unread notifications for a user."""
    return int(
        db.session.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        ).scalar_one()
    )


def list_recent_notifications(user_id: int, limit: int = 8) -> list[Notification]:
    """Return the most recent notifications for the topbar bell dropdown."""
    return list(
        db.session.execute(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
        ).scalars().all()
    )


def mark_all_read(user_id: int) -> None:
    """Mark all unread notifications for a user as read."""
    db.session.execute(
        update(Notification)
        .where(Notification.user_id == user_id, Notification.is_read.is_(False))
        .values(is_read=True)
    )
    db.session.commit()
