"""Analytics and KPI aggregation service for Admin Dashboard and Home stats."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from courseapplication.extensions import db
from courseapplication.models import (
    ROLE_INSTRUCTOR,
    ROLE_STUDENT,
    STATUS_ENROLLED,
    Course,
    Enrollment,
    User,
)


def get_public_stats() -> dict[str, int]:
    """Return lightweight public statistics for the home page."""
    return {
        "total_courses": int(db.session.execute(select(func.count(Course.id))).scalar_one()),
        "total_instructors": int(
            db.session.execute(
                select(func.count(User.id)).where(User.role == ROLE_INSTRUCTOR)
            ).scalar_one()
        ),
        "total_students": int(
            db.session.execute(
                select(func.count(User.id)).where(User.role == ROLE_STUDENT)
            ).scalar_one()
        ),
        "active_enrollments": int(
            db.session.execute(
                select(func.count(Enrollment.id)).where(Enrollment.status == STATUS_ENROLLED)
            ).scalar_one()
        ),
    }


def get_admin_dashboard_metrics() -> dict[str, Any]:
    """Aggregate KPIs, seat fill rates, top courses, and recent enrollments."""
    stats = get_public_stats()

    total_capacity = int(
        db.session.execute(select(func.coalesce(func.sum(Course.capacity), 0))).scalar_one()
    )
    fill_rate = (
        round((stats["active_enrollments"] / total_capacity) * 100, 1)
        if total_capacity > 0
        else 0.0
    )

    top_rows = db.session.execute(
        select(Course, func.count(Enrollment.id).label("enrolled_count"))
        .outerjoin(
            Enrollment,
            (Enrollment.course_id == Course.id) & (Enrollment.status == STATUS_ENROLLED),
        )
        .options(joinedload(Course.instructor))
        .group_by(Course.id)
        .order_by(func.count(Enrollment.id).desc(), Course.code.asc())
        .limit(5)
    ).all()

    top_courses = [
        {
            "course": course,
            "enrolled_count": int(count),
            "fill_pct": round((int(count) / course.capacity) * 100, 1) if course.capacity else 0.0,
        }
        for course, count in top_rows
    ]

    recent_enrollments = list(
        db.session.execute(
            select(Enrollment)
            .options(joinedload(Enrollment.student), joinedload(Enrollment.course))
            .where(Enrollment.status == STATUS_ENROLLED)
            .order_by(Enrollment.registered_at.desc())
            .limit(8)
        ).scalars().all()
    )

    return {
        **stats,
        "total_capacity": total_capacity,
        "fill_rate": fill_rate,
        "top_courses": top_courses,
        "recent_enrollments": recent_enrollments,
    }
