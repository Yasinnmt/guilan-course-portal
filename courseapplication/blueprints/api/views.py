"""Versioned JSON REST API (/api/v1) reusing the shared domain service layer."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, current_app, jsonify, request
from flask_login import current_user
from sqlalchemy import text

from courseapplication.exceptions import NotFoundError
from courseapplication.extensions import db
from courseapplication.i18n import get_locale
from courseapplication.models import ROLE_INSTRUCTOR, ROLE_STUDENT, Course
from courseapplication.services import course_service, enrollment_service, schedule_service

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


def _serialize_course(course: Course, enrolled_count: int, lang: str) -> dict[str, Any]:
    return {
        "id": course.id,
        "code": course.code,
        "title": course.localized_title(lang),
        "title_en": course.title_en,
        "title_fa": course.title_fa,
        "description": course.localized_description(lang),
        "credits": course.credits,
        "day_of_week": course.day_of_week,
        "start_time": course.start_time.strftime("%H:%M"),
        "end_time": course.end_time.strftime("%H:%M"),
        "duration_hours": course.duration_hours,
        "capacity": course.capacity,
        "enrolled_count": enrolled_count,
        "available_seats": max(0, course.capacity - enrolled_count),
        "tuition_fee": course.tuition_fee,
        "instructor": (
            {
                "id": course.instructor.id,
                "full_name": course.instructor.full_name,
                "username": course.instructor.username,
            }
            if course.instructor
            else None
        ),
        "prerequisite": (
            {
                "id": course.prerequisite.id,
                "code": course.prerequisite.code,
                "title": course.prerequisite.localized_title(lang),
            }
            if course.prerequisite
            else None
        ),
    }


@api_bp.route("/health")
def health():
    """Health check endpoint verifying application and database connectivity."""
    try:
        db.session.execute(text("SELECT 1"))
        db_status = "connected"
        http_code = 200
    except Exception:
        db_status = "unavailable"
        http_code = 503

    return (
        jsonify(
            {
                "status": "ok" if http_code == 200 else "degraded",
                "database": db_status,
                "version": current_app.config.get("APP_VERSION", "2.0.0"),
            }
        ),
        http_code,
    )


@api_bp.route("/courses")
def list_courses_api():
    """Return searchable, filterable, paginated JSON course catalog."""
    q = request.args.get("q", "").strip() or None
    day = request.args.get("day", "").strip() or None
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 9, type=int)
    lang = get_locale()

    result = course_service.list_courses(q=q, day=day, page=page, per_page=per_page)
    return jsonify(
        {
            "items": [
                _serialize_course(c, result.seat_counts.get(c.id, 0), lang) for c in result.items
            ],
            "pagination": {
                "total": result.total,
                "page": result.page,
                "per_page": result.per_page,
                "pages": result.pages,
                "has_prev": result.has_prev,
                "has_next": result.has_next,
            },
        }
    )


@api_bp.route("/courses/<int:course_id>")
def course_detail_api(course_id: int):
    """Return detailed JSON metadata for a single course."""
    lang = get_locale()
    try:
        course, enrolled_count = course_service.get_course_detail(course_id)
    except NotFoundError:
        return jsonify({"error": "not_found", "message": "Course not found."}), 404
    return jsonify(_serialize_course(course, enrolled_count, lang))


@api_bp.route("/me/schedule")
def my_schedule_api():
    """Return the authenticated student or instructor's weekly schedule JSON."""
    if not current_user.is_authenticated:
        return jsonify({"error": "unauthorized", "message": "Authentication required."}), 401

    lang = get_locale()
    if current_user.role == ROLE_STUDENT:
        active_enrollments, _, _ = enrollment_service.get_student_courses_by_status(current_user.id)
        courses = [e.course for e in active_enrollments]
    elif current_user.role == ROLE_INSTRUCTOR:
        courses, _ = course_service.list_instructor_courses(current_user.id)
    else:
        return jsonify({"error": "forbidden", "message": "Schedule API is for students and instructors."}), 403

    timetable = schedule_service.build_weekly_timetable(courses)
    seat_counts = course_service.get_course_seat_counts([c.id for c in courses])

    return jsonify(
        {
            "user": {
                "id": current_user.id,
                "username": current_user.username,
                "full_name": current_user.full_name,
                "role": current_user.role,
            },
            "summary": {
                "total_courses": timetable["total_courses"],
                "total_credits": timetable["total_credits"],
                "total_hours": timetable["total_hours"],
                "max_credits": int(current_app.config.get("MAX_CREDITS_PER_TERM", 20)),
            },
            "courses": [
                _serialize_course(c, seat_counts.get(c.id, 0), lang) for c in courses
            ],
        }
    )
