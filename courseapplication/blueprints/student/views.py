"""Student routes: course catalog, enrollment, simulated checkout, timetable, .ics, and materials."""

from __future__ import annotations

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)
from flask_login import current_user, login_required

from courseapplication.decorators import role_required
from courseapplication.exceptions import AuthorizationError, DomainError, NotFoundError
from courseapplication.i18n import get_locale, t
from courseapplication.models import DAYS_OF_WEEK, ROLE_STUDENT
from courseapplication.services import (
    content_service,
    course_service,
    enrollment_service,
    schedule_service,
)

student_bp = Blueprint("student", __name__)


@student_bp.route("/student/courses")
@login_required
def view_courses():
    """Search, filter, and paginate available courses."""
    q = request.args.get("q", "").strip()
    day = request.args.get("day", "").strip()
    page = request.args.get("page", 1, type=int)
    per_page = int(current_app.config.get("COURSES_PER_PAGE", 9))

    result = course_service.list_courses(q=q or None, day=day or None, page=page, per_page=per_page)

    enrolled_ids: set[int] = set()
    passed_ids: set[int] = set()
    waitlisted_positions: dict[int, int] = {}
    if current_user.is_student():
        enrolled_ids, passed_ids, waitlisted_positions = enrollment_service.get_student_enrollment_maps(
            current_user.id
        )

    return render_template(
        "student/view_courses.html",
        pagination=result,
        enrolled_ids=enrolled_ids,
        passed_ids=passed_ids,
        waitlisted_positions=waitlisted_positions,
        q=q,
        day=day,
        days=DAYS_OF_WEEK,
    )


@student_bp.route("/student/register/<int:course_id>", methods=["POST"])
@role_required(ROLE_STUDENT)
def register_course(course_id: int):
    """Validate all enrollment rules before redirecting to simulated checkout."""
    try:
        course = enrollment_service.validate_enrollment(
            current_user.id, course_id, lang=get_locale()
        )
        session["pending_course_id"] = course.id
        return redirect(url_for("student.payment"))
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
        return redirect(url_for("student.view_courses"))


@student_bp.route("/student/payment", methods=["GET", "POST"])
@role_required(ROLE_STUDENT)
def payment():
    """Simulated tuition checkout with atomic re-validation on confirmation."""
    course_id = session.get("pending_course_id")
    if not course_id:
        flash(t("payment.no_pending"), "warning")
        return redirect(url_for("student.view_courses"))

    try:
        course, enrolled_count = course_service.get_course_detail(course_id)
    except NotFoundError:
        session.pop("pending_course_id", None)
        flash(t("errors.course_not_found"), "danger")
        return redirect(url_for("student.view_courses"))

    if request.method == "POST":
        outcome = request.form.get("result", "failure")
        session.pop("pending_course_id", None)
        if outcome == "success":
            try:
                enrollment = enrollment_service.complete_enrollment(
                    current_user.id, course.id, lang=get_locale()
                )
                flash(
                    t(
                        "payment.success_flash",
                        receipt=enrollment.receipt_ref or "",
                        course=course.localized_title(get_locale()),
                    ),
                    "success",
                )
                return redirect(url_for("student.my_schedule"))
            except DomainError as exc:
                flash(t(exc.message_key, **exc.context), "danger")
                return redirect(url_for("student.view_courses"))
        else:
            flash(t("payment.failed_flash"), "warning")
            return redirect(url_for("student.view_courses"))

    return render_template("student/payment.html", course=course, enrolled_count=enrolled_count)


@student_bp.route("/student/schedule")
@role_required(ROLE_STUDENT)
def my_schedule():
    """Render visual weekly timetable, credit summary, and active/waitlisted/passed lists."""
    active_enrollments, passed_enrollments, waitlisted_enrollments = (
        enrollment_service.get_student_courses_by_status(current_user.id)
    )
    active_courses = [e.course for e in active_enrollments]
    timetable = schedule_service.build_weekly_timetable(active_courses)
    max_credits = int(current_app.config.get("MAX_CREDITS_PER_TERM", 20))

    return render_template(
        "student/schedule.html",
        timetable=timetable,
        active_enrollments=active_enrollments,
        passed_enrollments=passed_enrollments,
        waitlisted_enrollments=waitlisted_enrollments,
        max_credits=max_credits,
    )


@student_bp.route("/student/schedule.ics")
@role_required(ROLE_STUDENT)
def export_schedule_ics():
    """Export the student's active weekly schedule as an RFC 5545 .ics calendar file."""
    active_enrollments, _, _ = enrollment_service.get_student_courses_by_status(current_user.id)
    active_courses = [e.course for e in active_enrollments]
    ics_payload = schedule_service.generate_ics(active_courses, lang=get_locale())
    return Response(
        ics_payload,
        mimetype="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="guilan-my-schedule.ics"'},
    )


@student_bp.route("/student/waitlist/<int:course_id>/join", methods=["POST"])
@role_required(ROLE_STUDENT)
def join_waitlist(course_id: int):
    """Join the FIFO waitlist for a full course."""
    try:
        course, _ = enrollment_service.join_waitlist(current_user.id, course_id, lang=get_locale())
        flash(t("courses.waitlist_joined", course=course.localized_title(get_locale())), "info")
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
    return redirect(url_for("student.view_courses"))


@student_bp.route("/student/waitlist/<int:course_id>/leave", methods=["POST"])
@role_required(ROLE_STUDENT)
def leave_waitlist(course_id: int):
    """Leave a course waitlist."""
    try:
        course = enrollment_service.leave_waitlist(current_user.id, course_id)
        flash(t("courses.waitlist_left", course=course.localized_title(get_locale())), "info")
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
    return redirect(url_for("student.my_schedule"))


@student_bp.route("/student/drop/<int:course_id>", methods=["POST"])
@role_required(ROLE_STUDENT)
def drop_course(course_id: int):
    """Drop an active enrolled course (blocks dropping passed courses)."""
    try:
        course = enrollment_service.drop_course(current_user.id, course_id)
        flash(t("schedule.drop_success", course=course.localized_title(get_locale())), "info")
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
    return redirect(url_for("student.my_schedule"))


@student_bp.route("/student/courses/<int:course_id>/contents")
@login_required
def view_course_contents(course_id: int):
    """View materials for an enrolled course (authorized students, course instructor, or admin)."""
    try:
        course, contents = content_service.list_course_contents(course_id, current_user)
    except AuthorizationError:
        abort(403)
    except NotFoundError:
        abort(404)

    embed_urls = {
        c.id: content_service.to_embed_url(c.content_body)
        for c in contents
        if c.content_type == "video"
    }
    return render_template(
        "student/contents.html",
        course=course,
        contents=contents,
        embed_urls=embed_urls,
    )


@student_bp.route("/content/<int:content_id>/download")
@login_required
def download_content(content_id: int):
    """Serve private course file attachments after strict authorization checks."""
    try:
        folder, stored_name, original_name = content_service.get_authorized_download(
            content_id, current_user
        )
    except AuthorizationError:
        abort(403)
    except NotFoundError:
        abort(404)

    return send_from_directory(
        directory=folder,
        path=stored_name,
        as_attachment=True,
        download_name=original_name,
    )
