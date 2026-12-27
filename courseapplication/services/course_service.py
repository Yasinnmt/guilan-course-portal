"""Course CRUD, prerequisite cycle detection, and eager-loaded catalog queries."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import time

from sqlalchemy import func, or_, select
from sqlalchemy.orm import joinedload

from courseapplication.exceptions import NotFoundError, ValidationError
from courseapplication.extensions import db
from courseapplication.models import (
    DAYS_OF_WEEK,
    ROLE_INSTRUCTOR,
    STATUS_ENROLLED,
    Course,
    Enrollment,
    User,
)
from courseapplication.services import audit_service, term_service
from courseapplication.services.content_service import remove_file_if_exists


@dataclass(slots=True)
class PaginatedCourses:
    """Container for paginated course results with precomputed seat counts."""

    items: list[Course]
    total: int
    page: int
    per_page: int
    pages: int
    seat_counts: dict[int, int]

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.pages


def detect_prerequisite_cycle(course_id: int | None, prerequisite_id: int | None) -> None:
    """Ensure setting `prerequisite_id` on `course_id` does not form a cycle."""
    if prerequisite_id is None:
        return
    if course_id is not None and prerequisite_id == course_id:
        raise ValidationError("errors.prerequisite_cycle")

    visited: set[int] = set()
    if course_id is not None:
        visited.add(course_id)

    current_id: int | None = prerequisite_id
    while current_id is not None:
        if current_id in visited:
            raise ValidationError("errors.prerequisite_cycle")
        visited.add(current_id)
        node = db.session.get(Course, current_id)
        if node is None:
            break
        current_id = node.prerequisite_id


def _validate_course_inputs(
    *,
    code: str,
    day_of_week: str,
    start_time: time,
    end_time: time,
    instructor_id: int | None,
    prerequisite_id: int | None,
    course_id: int | None = None,
) -> str:
    norm_code = code.strip().upper()
    existing_stmt = select(Course).where(Course.code == norm_code)
    if course_id is not None:
        existing_stmt = existing_stmt.where(Course.id != course_id)
    if db.session.execute(existing_stmt).scalar_one_or_none():
        raise ValidationError("errors.course_code_exists", code=norm_code)

    if day_of_week not in DAYS_OF_WEEK:
        raise ValidationError("errors.invalid_time_range")
    if end_time <= start_time:
        raise ValidationError("errors.invalid_time_range")

    if instructor_id is not None:
        instructor = db.session.get(User, instructor_id)
        if instructor is None or instructor.role != ROLE_INSTRUCTOR:
            raise ValidationError("errors.invalid_instructor")

    if prerequisite_id is not None:
        prereq = db.session.get(Course, prerequisite_id)
        if prereq is None:
            raise NotFoundError("errors.course_not_found")
        detect_prerequisite_cycle(course_id, prerequisite_id)

    return norm_code


def create_course(
    *,
    code: str,
    title_en: str,
    title_fa: str,
    description_en: str,
    description_fa: str,
    credits: int,
    instructor_id: int | None,
    day_of_week: str,
    start_time: time,
    end_time: time,
    capacity: int,
    tuition_fee: int,
    prerequisite_id: int | None,
    term_id: int | None = None,
    actor: User | None = None,
) -> Course:
    """Validate and create a new bilingual course."""
    norm_code = _validate_course_inputs(
        code=code,
        day_of_week=day_of_week,
        start_time=start_time,
        end_time=end_time,
        instructor_id=instructor_id,
        prerequisite_id=prerequisite_id,
    )
    if term_id is None:
        active_term = term_service.get_active_term()
        term_id = active_term.id if active_term else None

    course = Course(
        code=norm_code,
        title_en=title_en.strip(),
        title_fa=title_fa.strip(),
        description_en=(description_en or "").strip(),
        description_fa=(description_fa or "").strip(),
        credits=credits,
        instructor_id=instructor_id,
        term_id=term_id,
        day_of_week=day_of_week,
        start_time=start_time,
        end_time=end_time,
        capacity=capacity,
        tuition_fee=tuition_fee,
        prerequisite_id=prerequisite_id,
    )
    db.session.add(course)
    db.session.flush()
    audit_service.record_event(
        action="course.created",
        target_type="course",
        target_id=course.id,
        details=f"Created course {course.code}",
        actor=actor,
    )
    db.session.commit()
    return course


def update_course(
    course_id: int,
    *,
    code: str,
    title_en: str,
    title_fa: str,
    description_en: str,
    description_fa: str,
    credits: int,
    instructor_id: int | None,
    day_of_week: str,
    start_time: time,
    end_time: time,
    capacity: int,
    tuition_fee: int,
    prerequisite_id: int | None,
    actor: User | None = None,
) -> Course:
    """Validate and update an existing course."""
    course = db.session.get(Course, course_id)
    if course is None:
        raise NotFoundError("errors.course_not_found")

    norm_code = _validate_course_inputs(
        code=code,
        day_of_week=day_of_week,
        start_time=start_time,
        end_time=end_time,
        instructor_id=instructor_id,
        prerequisite_id=prerequisite_id,
        course_id=course.id,
    )
    course.code = norm_code
    course.title_en = title_en.strip()
    course.title_fa = title_fa.strip()
    course.description_en = (description_en or "").strip()
    course.description_fa = (description_fa or "").strip()
    course.credits = credits
    course.instructor_id = instructor_id
    course.day_of_week = day_of_week
    course.start_time = start_time
    course.end_time = end_time
    course.capacity = capacity
    course.tuition_fee = tuition_fee
    course.prerequisite_id = prerequisite_id
    audit_service.record_event(
        action="course.updated",
        target_type="course",
        target_id=course.id,
        details=f"Updated course {course.code}",
        actor=actor,
    )
    db.session.commit()
    return course


def delete_course(course_id: int, actor: User | None = None) -> Course:
    """Delete a course, clean up physical content files, and clear dependent prerequisites."""
    course = db.session.execute(
        select(Course).options(joinedload(Course.contents)).where(Course.id == course_id)
    ).unique().scalar_one_or_none()
    if course is None:
        raise NotFoundError("errors.course_not_found")

    file_paths = [content.file_path for content in course.contents if content.file_path]

    dependents = db.session.execute(
        select(Course).where(Course.prerequisite_id == course.id)
    ).scalars().all()
    for dep in dependents:
        dep.prerequisite_id = None

    audit_service.record_event(
        action="course.deleted",
        target_type="course",
        target_id=course.id,
        details=f"Deleted course {course.code}",
        actor=actor,
    )
    db.session.delete(course)
    db.session.commit()

    for path in file_paths:
        remove_file_if_exists(path)
    return course


def get_course_seat_counts(course_ids: list[int]) -> dict[int, int]:
    """Compute active enrollment counts for a batch of courses in one SQL query."""
    if not course_ids:
        return {}
    rows = db.session.execute(
        select(Enrollment.course_id, func.count(Enrollment.id))
        .where(Enrollment.course_id.in_(course_ids), Enrollment.status == STATUS_ENROLLED)
        .group_by(Enrollment.course_id)
    ).all()
    return {cid: int(count) for cid, count in rows}


def get_course_detail(course_id: int) -> tuple[Course, int]:
    """Return a single course with eager relations and active seat count."""
    course = db.session.execute(
        select(Course)
        .options(joinedload(Course.instructor), joinedload(Course.prerequisite))
        .where(Course.id == course_id)
    ).scalar_one_or_none()
    if course is None:
        raise NotFoundError("errors.course_not_found")
    counts = get_course_seat_counts([course.id])
    return course, counts.get(course.id, 0)


def list_courses(
    *,
    q: str | None = None,
    day: str | None = None,
    page: int = 1,
    per_page: int = 9,
) -> PaginatedCourses:
    """Server-side searchable, filterable, paginated course catalog with zero N+1 queries."""
    page = max(1, page)
    per_page = max(1, min(50, per_page))

    base_stmt = select(Course).outerjoin(User, Course.instructor_id == User.id)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        base_stmt = base_stmt.where(
            or_(
                Course.code.ilike(pattern),
                Course.title_en.ilike(pattern),
                Course.title_fa.ilike(pattern),
                User.full_name.ilike(pattern),
            )
        )
    if day and day in DAYS_OF_WEEK:
        base_stmt = base_stmt.where(Course.day_of_week == day)

    total = int(
        db.session.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    )
    pages = max(1, math.ceil(total / per_page))
    page = min(page, pages)

    items_stmt = (
        base_stmt.options(joinedload(Course.instructor), joinedload(Course.prerequisite))
        .order_by(Course.code.asc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    items = list(db.session.execute(items_stmt).scalars().all())
    seat_counts = get_course_seat_counts([c.id for c in items])

    return PaginatedCourses(
        items=items,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
        seat_counts=seat_counts,
    )


def list_instructors() -> list[User]:
    """Return all users with the instructor role ordered by name."""
    return list(
        db.session.execute(
            select(User).where(User.role == ROLE_INSTRUCTOR).order_by(User.full_name.asc())
        ).scalars().all()
    )


def list_all_courses_brief(exclude_id: int | None = None) -> list[Course]:
    """Return courses for prerequisite dropdown selection."""
    stmt = select(Course).order_by(Course.code.asc())
    if exclude_id is not None:
        stmt = stmt.where(Course.id != exclude_id)
    return list(db.session.execute(stmt).scalars().all())


def list_instructor_courses(instructor_id: int) -> tuple[list[Course], dict[int, int]]:
    """Return all courses taught by an instructor along with active enrollment counts."""
    courses = list(
        db.session.execute(
            select(Course)
            .options(joinedload(Course.prerequisite))
            .where(Course.instructor_id == instructor_id)
            .order_by(Course.day_of_week.asc(), Course.start_time.asc())
        ).scalars().all()
    )
    seat_counts = get_course_seat_counts([c.id for c in courses])
    return courses, seat_counts
