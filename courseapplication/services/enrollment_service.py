"""Academic enrollment validation, row-locked checkout, smart waitlist, drop, and grading."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from flask import current_app
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from courseapplication.exceptions import (
    AuthorizationError,
    EnrollmentError,
    NotFoundError,
    ValidationError,
)
from courseapplication.extensions import db
from courseapplication.i18n import format_day
from courseapplication.models import (
    PAYMENT_PAID,
    ROLE_ADMIN,
    ROLE_INSTRUCTOR,
    STATUS_DROPPED,
    STATUS_ENROLLED,
    STATUS_PASSED,
    STATUS_WAITLISTED,
    Course,
    Enrollment,
    User,
)
from courseapplication.services import audit_service, notification_service


def _lock_course_row(course_id: int) -> None:
    """Acquire a row-level lock on PostgreSQL/MySQL to prevent last-seat race conditions."""
    dialect = db.session.bind.dialect.name if db.session.bind is not None else "sqlite"
    if dialect != "sqlite":
        db.session.execute(select(Course.id).where(Course.id == course_id).with_for_update())


def get_active_enrolled_count(course_id: int) -> int:
    """Count currently enrolled (active) seats in a course."""
    return int(
        db.session.execute(
            select(func.count(Enrollment.id)).where(
                Enrollment.course_id == course_id,
                Enrollment.status == STATUS_ENROLLED,
            )
        ).scalar_one()
    )


def get_student_enrollment_maps(student_id: int) -> tuple[set[int], set[int], dict[int, int]]:
    """Return (enrolled_ids, passed_ids, waitlisted_positions) for a student."""
    rows = db.session.execute(
        select(Enrollment.course_id, Enrollment.status).where(
            Enrollment.student_id == student_id,
            Enrollment.status.in_((STATUS_ENROLLED, STATUS_PASSED, STATUS_WAITLISTED)),
        )
    ).all()
    enrolled_ids = {cid for cid, st in rows if st == STATUS_ENROLLED}
    passed_ids = {cid for cid, st in rows if st == STATUS_PASSED}
    waitlisted_ids = [cid for cid, st in rows if st == STATUS_WAITLISTED]

    waitlist_positions: dict[int, int] = {}
    for cid in waitlisted_ids:
        queue = list(
            db.session.execute(
                select(Enrollment.student_id)
                .where(Enrollment.course_id == cid, Enrollment.status == STATUS_WAITLISTED)
                .order_by(Enrollment.registered_at.asc(), Enrollment.id.asc())
            ).scalars().all()
        )
        if student_id in queue:
            waitlist_positions[cid] = queue.index(student_id) + 1

    return enrolled_ids, passed_ids, waitlist_positions


def get_student_courses_by_status(
    student_id: int,
) -> tuple[list[Enrollment], list[Enrollment], list[Enrollment]]:
    """Return eager-loaded (active, passed, waitlisted) enrollments for a student."""
    rows = list(
        db.session.execute(
            select(Enrollment)
            .options(joinedload(Enrollment.course).joinedload(Course.instructor))
            .where(
                Enrollment.student_id == student_id,
                Enrollment.status.in_((STATUS_ENROLLED, STATUS_PASSED, STATUS_WAITLISTED)),
            )
            .order_by(Enrollment.registered_at.desc())
        ).scalars().all()
    )
    active = [e for e in rows if e.status == STATUS_ENROLLED]
    passed = [e for e in rows if e.status == STATUS_PASSED]
    waitlisted = [e for e in rows if e.status == STATUS_WAITLISTED]
    return active, passed, waitlisted


def _check_academic_eligibility(
    student_id: int,
    course: Course,
    lang: str,
    *,
    allow_already_waitlisted: bool = False,
) -> Enrollment | None:
    """Verify term window, duplicate state, prerequisite, schedule overlap, and credit cap."""
    # Term registration window check
    if course.term is not None and (not course.term.is_active or not course.term.registration_open):
        raise EnrollmentError("errors.registration_closed")

    existing = db.session.execute(
        select(Enrollment).where(
            Enrollment.student_id == student_id,
            Enrollment.course_id == course.id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        if existing.status == STATUS_ENROLLED:
            raise EnrollmentError("errors.already_enrolled")
        if existing.status == STATUS_PASSED:
            raise EnrollmentError("errors.already_passed")
        if existing.status == STATUS_WAITLISTED and not allow_already_waitlisted:
            raise EnrollmentError("errors.already_waitlisted")

    # Prerequisite check
    if course.prerequisite_id is not None:
        passed_prereq = db.session.execute(
            select(Enrollment).where(
                Enrollment.student_id == student_id,
                Enrollment.course_id == course.prerequisite_id,
                Enrollment.status == STATUS_PASSED,
            )
        ).scalar_one_or_none()
        if passed_prereq is None:
            prereq_title = (
                course.prerequisite.localized_title(lang)
                if course.prerequisite
                else str(course.prerequisite_id)
            )
            raise EnrollmentError(
                "errors.prerequisite_not_met",
                prereq=prereq_title,
                course=course.localized_title(lang),
            )

    active_enrollments = list(
        db.session.execute(
            select(Enrollment)
            .options(joinedload(Enrollment.course))
            .where(
                Enrollment.student_id == student_id,
                Enrollment.status == STATUS_ENROLLED,
            )
        ).scalars().all()
    )

    # Schedule overlap check
    for reg in active_enrollments:
        other = reg.course
        if other.day_of_week == course.day_of_week:
            if course.start_time < other.end_time and course.end_time > other.start_time:
                raise EnrollmentError(
                    "errors.time_conflict",
                    other=other.localized_title(lang),
                    day=format_day(course.day_of_week, lang),
                    time=other.time_range_str,
                )

    # Credit cap check
    max_credits = int(current_app.config.get("MAX_CREDITS_PER_TERM", 20))
    current_credits = sum(reg.course.credits for reg in active_enrollments)
    if current_credits + course.credits > max_credits:
        raise EnrollmentError(
            "errors.credit_limit_exceeded",
            current=current_credits,
            adding=course.credits,
            max=max_credits,
        )

    return existing


def validate_enrollment(student_id: int, course_id: int, lang: str = "fa") -> Course:
    """Enforce all academic enrollment invariants before payment or commit."""
    course = db.session.execute(
        select(Course)
        .options(
            joinedload(Course.prerequisite),
            joinedload(Course.instructor),
            joinedload(Course.term),
        )
        .where(Course.id == course_id)
    ).scalar_one_or_none()
    if course is None:
        raise NotFoundError("errors.course_not_found")

    # Check capacity after existing status/term/academic checks
    if course.term is not None and (not course.term.is_active or not course.term.registration_open):
        raise EnrollmentError("errors.registration_closed")

    existing = db.session.execute(
        select(Enrollment).where(
            Enrollment.student_id == student_id,
            Enrollment.course_id == course.id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        if existing.status == STATUS_ENROLLED:
            raise EnrollmentError("errors.already_enrolled")
        if existing.status == STATUS_PASSED:
            raise EnrollmentError("errors.already_passed")

    if get_active_enrolled_count(course.id) >= course.capacity:
        raise EnrollmentError("errors.course_full")

    _check_academic_eligibility(student_id, course, lang, allow_already_waitlisted=True)
    return course


def complete_enrollment(student_id: int, course_id: int, lang: str = "fa") -> Enrollment:
    """Acquire row lock, re-validate atomically, and persist or reactivate enrollment."""
    _lock_course_row(course_id)
    course = validate_enrollment(student_id, course_id, lang=lang)

    now = datetime.now(UTC)
    receipt = f"GUP-{now.year}-{uuid.uuid4().hex[:6].upper()}"

    existing = db.session.execute(
        select(Enrollment).where(
            Enrollment.student_id == student_id,
            Enrollment.course_id == course_id,
        )
    ).scalar_one_or_none()

    if existing is not None and existing.status in (STATUS_DROPPED, STATUS_WAITLISTED):
        existing.status = STATUS_ENROLLED
        existing.payment_status = PAYMENT_PAID
        existing.receipt_ref = receipt
        existing.registered_at = now
        enrollment = existing
    else:
        enrollment = Enrollment(
            student_id=student_id,
            course_id=course_id,
            status=STATUS_ENROLLED,
            payment_status=PAYMENT_PAID,
            receipt_ref=receipt,
            registered_at=now,
        )
        db.session.add(enrollment)

    actor = db.session.get(User, student_id)
    audit_service.record_event(
        action="enrollment.completed",
        target_type="course",
        target_id=course.id,
        details=f"Enrolled in {course.code} (receipt={receipt})",
        actor=actor,
    )
    db.session.commit()
    return enrollment


def join_waitlist(student_id: int, course_id: int, lang: str = "fa") -> tuple[Course, Enrollment]:
    """Place an eligible student onto the FIFO waitlist of a full course."""
    _lock_course_row(course_id)
    course = db.session.execute(
        select(Course)
        .options(
            joinedload(Course.prerequisite),
            joinedload(Course.term),
        )
        .where(Course.id == course_id)
    ).scalar_one_or_none()
    if course is None:
        raise NotFoundError("errors.course_not_found")

    if get_active_enrolled_count(course.id) < course.capacity:
        raise EnrollmentError("errors.course_not_full_for_waitlist")

    existing = _check_academic_eligibility(student_id, course, lang, allow_already_waitlisted=False)
    now = datetime.now(UTC)
    if existing is not None and existing.status == STATUS_DROPPED:
        existing.status = STATUS_WAITLISTED
        existing.registered_at = now
        enrollment = existing
    else:
        enrollment = Enrollment(
            student_id=student_id,
            course_id=course.id,
            status=STATUS_WAITLISTED,
            payment_status=PAYMENT_PAID,
            registered_at=now,
        )
        db.session.add(enrollment)

    actor = db.session.get(User, student_id)
    audit_service.record_event(
        action="enrollment.waitlist_joined",
        target_type="course",
        target_id=course.id,
        details=f"Joined waitlist for {course.code}",
        actor=actor,
    )
    db.session.commit()
    return course, enrollment


def leave_waitlist(student_id: int, course_id: int) -> Course:
    """Remove a student from a course waitlist."""
    enrollment = db.session.execute(
        select(Enrollment)
        .options(joinedload(Enrollment.course))
        .where(Enrollment.student_id == student_id, Enrollment.course_id == course_id)
    ).scalar_one_or_none()
    if enrollment is None or enrollment.status != STATUS_WAITLISTED:
        raise EnrollmentError("errors.not_waitlisted")

    enrollment.status = STATUS_DROPPED
    actor = db.session.get(User, student_id)
    audit_service.record_event(
        action="enrollment.waitlist_left",
        target_type="course",
        target_id=enrollment.course_id,
        details=f"Left waitlist for {enrollment.course.code}",
        actor=actor,
    )
    db.session.commit()
    return enrollment.course


def _promote_next_waitlisted(course: Course) -> Enrollment | None:
    """Atomically promote the earliest eligible FIFO waitlisted student into an open seat."""
    candidates = list(
        db.session.execute(
            select(Enrollment)
            .options(joinedload(Enrollment.student))
            .where(Enrollment.course_id == course.id, Enrollment.status == STATUS_WAITLISTED)
            .order_by(Enrollment.registered_at.asc(), Enrollment.id.asc())
        ).scalars().all()
    )
    for candidate in candidates:
        try:
            _check_academic_eligibility(
                candidate.student_id,
                course,
                lang="en",
                allow_already_waitlisted=True,
            )
        except EnrollmentError:
            continue

        now = datetime.now(UTC)
        receipt = f"GUP-WL-{uuid.uuid4().hex[:6].upper()}"
        candidate.status = STATUS_ENROLLED
        candidate.payment_status = PAYMENT_PAID
        candidate.receipt_ref = receipt
        candidate.registered_at = now

        audit_service.record_event(
            action="enrollment.waitlist_promoted",
            target_type="course",
            target_id=course.id,
            details=f"Auto-promoted {candidate.student.username} into {course.code} (receipt={receipt})",
            actor=candidate.student,
        )
        notification_service.notify_user(
            user_id=candidate.student_id,
            title_key="notifications.waitlist_promoted_title",
            body_key="notifications.waitlist_promoted_body",
            params={"course": course.code, "receipt": receipt},
            link_url="/student/schedule",
        )
        return candidate
    return None


def drop_course(student_id: int, course_id: int) -> Course:
    """Drop an active enrollment, forbid dropping passed courses, and auto-promote waitlist."""
    _lock_course_row(course_id)
    enrollment = db.session.execute(
        select(Enrollment)
        .options(
            joinedload(Enrollment.course).joinedload(Course.prerequisite),
            joinedload(Enrollment.course).joinedload(Course.term),
        )
        .where(
            Enrollment.student_id == student_id,
            Enrollment.course_id == course_id,
        )
    ).scalar_one_or_none()

    if enrollment is None or enrollment.status in (STATUS_DROPPED, STATUS_WAITLISTED):
        raise EnrollmentError("errors.not_enrolled")
    if enrollment.status == STATUS_PASSED:
        raise EnrollmentError("errors.cannot_drop_passed")

    course = enrollment.course
    enrollment.status = STATUS_DROPPED
    db.session.flush()

    actor = db.session.get(User, student_id)
    audit_service.record_event(
        action="enrollment.dropped",
        target_type="course",
        target_id=course.id,
        details=f"Dropped course {course.code}",
        actor=actor,
    )

    if get_active_enrolled_count(course.id) < course.capacity:
        _promote_next_waitlisted(course)

    db.session.commit()
    return course


def get_course_roster(course_id: int, actor: User) -> tuple[Course, list[Enrollment]]:
    """Return active and passed enrollments for a course (admin or assigned instructor only)."""
    course = db.session.get(Course, course_id)
    if course is None:
        raise NotFoundError("errors.course_not_found")

    if actor.role != ROLE_ADMIN and not (
        actor.role == ROLE_INSTRUCTOR and course.instructor_id == actor.id
    ):
        raise AuthorizationError("errors.unauthorized_action")

    enrollments = list(
        db.session.execute(
            select(Enrollment)
            .options(joinedload(Enrollment.student))
            .where(
                Enrollment.course_id == course.id,
                Enrollment.status.in_((STATUS_ENROLLED, STATUS_PASSED, STATUS_WAITLISTED)),
            )
            .order_by(Enrollment.registered_at.asc())
        ).scalars().all()
    )
    return course, enrollments


def update_student_status(enrollment_id: int, new_status: str, actor: User) -> Enrollment:
    """Allow an admin or assigned instructor to mark a student as passed or enrolled."""
    if new_status not in (STATUS_ENROLLED, STATUS_PASSED):
        raise ValidationError("errors.invalid_status")

    enrollment = db.session.execute(
        select(Enrollment)
        .options(joinedload(Enrollment.course), joinedload(Enrollment.student))
        .where(Enrollment.id == enrollment_id)
    ).scalar_one_or_none()
    if enrollment is None:
        raise NotFoundError("errors.course_not_found")

    course = enrollment.course
    if actor.role != ROLE_ADMIN and not (
        actor.role == ROLE_INSTRUCTOR and course.instructor_id == actor.id
    ):
        raise AuthorizationError("errors.unauthorized_action")

    old_status = enrollment.status
    enrollment.status = new_status
    audit_service.record_event(
        action="grade.updated",
        target_type="enrollment",
        target_id=enrollment.id,
        details=f"{enrollment.student.username} in {course.code}: {old_status} -> {new_status}",
        actor=actor,
    )
    if new_status == STATUS_PASSED:
        notification_service.notify_user(
            user_id=enrollment.student_id,
            title_key="notifications.status_passed_title",
            body_key="notifications.status_passed_body",
            params={"course": course.code},
            link_url="/student/schedule",
        )
    db.session.commit()
    return enrollment
