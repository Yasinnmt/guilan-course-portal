"""Instructor routes: teaching timetable, student roster grading, and content CRUD."""

from __future__ import annotations

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user

from courseapplication.decorators import role_required
from courseapplication.exceptions import AuthorizationError, DomainError, NotFoundError
from courseapplication.extensions import db
from courseapplication.forms import CourseContentForm
from courseapplication.i18n import format_content_type, format_status, get_locale, t
from courseapplication.models import (
    ROLE_ADMIN,
    ROLE_INSTRUCTOR,
    VALID_CONTENT_TYPES,
    CourseContent,
)
from courseapplication.services import (
    content_service,
    course_service,
    enrollment_service,
    schedule_service,
)

instructor_bp = Blueprint("instructor", __name__, url_prefix="/instructor")


def _localize_content_form(form: CourseContentForm) -> None:
    lang = get_locale()
    form.content_type.choices = [(ct, format_content_type(ct, lang)) for ct in VALID_CONTENT_TYPES]


@instructor_bp.route("/dashboard")
@role_required(ROLE_INSTRUCTOR, ROLE_ADMIN)
def dashboard():
    """Render teaching timetable and assigned course overview for an instructor."""
    courses, seat_counts = course_service.list_instructor_courses(current_user.id)
    timetable = schedule_service.build_weekly_timetable(courses)
    total_students = sum(seat_counts.values())
    return render_template(
        "instructor/dashboard.html",
        courses=courses,
        seat_counts=seat_counts,
        timetable=timetable,
        total_students=total_students,
    )


@instructor_bp.route("/schedule.ics")
@role_required(ROLE_INSTRUCTOR)
def export_schedule_ics():
    """Download instructor teaching schedule as an RFC 5545 .ics calendar file."""
    courses, _ = course_service.list_instructor_courses(current_user.id)
    ics_payload = schedule_service.generate_ics(courses, lang=get_locale())
    return Response(
        ics_payload,
        mimetype="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="guilan-teaching-schedule.ics"'},
    )


@instructor_bp.route("/courses/<int:course_id>/roster")
@role_required(ROLE_INSTRUCTOR, ROLE_ADMIN)
def course_roster(course_id: int):
    """Display enrolled and passed students for a course."""
    try:
        course, enrollments = enrollment_service.get_course_roster(course_id, current_user)
    except AuthorizationError:
        abort(403)
    except NotFoundError:
        abort(404)
    return render_template("instructor/course_roster.html", course=course, enrollments=enrollments)


@instructor_bp.route("/enrollments/<int:enrollment_id>/status", methods=["POST"])
@role_required(ROLE_INSTRUCTOR, ROLE_ADMIN)
def update_enrollment_status(enrollment_id: int):
    """Toggle student enrollment status between enrolled and passed."""
    new_status = request.form.get("status", "").strip()
    try:
        enrollment = enrollment_service.update_student_status(
            enrollment_id, new_status, actor=current_user
        )
        flash(t("instructor.status_updated", status=format_status(enrollment.status)), "success")
        return redirect(url_for("instructor.course_roster", course_id=enrollment.course_id))
    except AuthorizationError:
        abort(403)
    except NotFoundError:
        abort(404)
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
        return redirect(url_for("instructor.dashboard"))


@instructor_bp.route("/courses/<int:course_id>/contents")
@role_required(ROLE_INSTRUCTOR, ROLE_ADMIN)
def manage_contents(course_id: int):
    """List materials for a course with edit/delete controls for owner instructor or admin."""
    try:
        course, contents = content_service.list_course_contents(course_id, current_user)
    except AuthorizationError:
        abort(403)
    except NotFoundError:
        abort(404)
    if not content_service.can_manage_course_content(current_user, course):
        abort(403)
    embed_urls = {
        c.id: content_service.to_embed_url(c.content_body)
        for c in contents
        if c.content_type == "video"
    }
    return render_template(
        "instructor/contents.html",
        course=course,
        contents=contents,
        embed_urls=embed_urls,
    )


@instructor_bp.route("/courses/<int:course_id>/contents/add", methods=["GET", "POST"])
@role_required(ROLE_INSTRUCTOR, ROLE_ADMIN)
def add_content(course_id: int):
    """Create new text, video, or uploaded file material for a course."""
    try:
        course, _ = course_service.get_course_detail(course_id)
    except NotFoundError:
        abort(404)
    if not content_service.can_manage_course_content(current_user, course):
        abort(403)

    form = CourseContentForm()
    _localize_content_form(form)
    if form.validate_on_submit():
        try:
            content_service.create_content(
                course_id=course.id,
                actor=current_user,
                title=form.title.data,
                content_type=form.content_type.data,
                content_body=form.content_body.data,
                file_storage=form.file.data,
            )
            flash(t("contents.added_success"), "success")
            return redirect(url_for("instructor.manage_contents", course_id=course.id))
        except AuthorizationError:
            abort(403)
        except DomainError as exc:
            flash(t(exc.message_key, **exc.context), "danger")

    return render_template(
        "instructor/content_form.html",
        form=form,
        course=course,
        content=None,
        is_edit=False,
    )


@instructor_bp.route("/courses/<int:course_id>/contents/<int:content_id>/edit", methods=["GET", "POST"])
@role_required(ROLE_INSTRUCTOR, ROLE_ADMIN)
def edit_content(course_id: int, content_id: int):
    """Edit an existing course material item."""
    try:
        course, _ = course_service.get_course_detail(course_id)
    except NotFoundError:
        abort(404)
    if not content_service.can_manage_course_content(current_user, course):
        abort(403)

    content = db.session.get(CourseContent, content_id)
    if content is None or content.course_id != course.id:
        abort(404)

    form = CourseContentForm(obj=content)
    _localize_content_form(form)
    if form.validate_on_submit():
        try:
            content_service.update_content(
                content_id=content.id,
                actor=current_user,
                title=form.title.data,
                content_type=form.content_type.data,
                content_body=form.content_body.data,
                file_storage=form.file.data,
            )
            flash(t("contents.updated_success"), "success")
            return redirect(url_for("instructor.manage_contents", course_id=course.id))
        except AuthorizationError:
            abort(403)
        except DomainError as exc:
            flash(t(exc.message_key, **exc.context), "danger")

    return render_template(
        "instructor/content_form.html",
        form=form,
        course=course,
        content=content,
        is_edit=True,
    )


@instructor_bp.route("/courses/<int:course_id>/contents/<int:content_id>/delete", methods=["POST"])
@role_required(ROLE_INSTRUCTOR, ROLE_ADMIN)
def delete_content(course_id: int, content_id: int):
    """Delete a course material item and remove its file from disk."""
    try:
        content = db.session.get(CourseContent, content_id)
        if content is None or content.course_id != course_id:
            abort(404)
        content_service.delete_content(content_id, actor=current_user)
        flash(t("contents.deleted_success"), "success")
    except AuthorizationError:
        abort(403)
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
    return redirect(url_for("instructor.manage_contents", course_id=course_id))
