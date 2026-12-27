"""Admin routes: KPI dashboard, course management CRUD, and safe user management."""

from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from courseapplication.decorators import role_required
from courseapplication.exceptions import DomainError
from courseapplication.forms import AcademicTermForm, AdminCreateUserForm, CourseForm
from courseapplication.i18n import format_day, format_role, get_locale, t
from courseapplication.models import DAYS_OF_WEEK, ROLE_ADMIN, VALID_ROLES
from courseapplication.services import (
    analytics_service,
    audit_service,
    auth_service,
    course_service,
    term_service,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _populate_course_form_choices(form: CourseForm, exclude_course_id: int | None = None) -> None:
    lang = get_locale()
    instructors = course_service.list_instructors()
    form.instructor_id.choices = [(0, t("courses.unassigned"))] + [
        (u.id, f"{u.full_name} ({u.username})") for u in instructors
    ]
    courses = course_service.list_all_courses_brief(exclude_id=exclude_course_id)
    form.prerequisite_id.choices = [(0, t("courses.no_prerequisite"))] + [
        (c.id, f"{c.code} — {c.localized_title(lang)}") for c in courses
    ]
    form.day_of_week.choices = [(d, format_day(d, lang)) for d in DAYS_OF_WEEK]


@admin_bp.route("/dashboard")
@role_required(ROLE_ADMIN)
def dashboard():
    """Render the administrator analytics KPI dashboard."""
    metrics = analytics_service.get_admin_dashboard_metrics()
    return render_template("admin/dashboard.html", metrics=metrics)


@admin_bp.route("/courses")
@role_required(ROLE_ADMIN)
def manage_courses():
    """List courses with server-side search, day filter, and pagination."""
    q = request.args.get("q", "").strip()
    day = request.args.get("day", "").strip()
    page = request.args.get("page", 1, type=int)
    per_page = int(current_app.config.get("ADMIN_PER_PAGE", 12))

    result = course_service.list_courses(q=q or None, day=day or None, page=page, per_page=per_page)
    return render_template(
        "admin/manage_courses.html",
        pagination=result,
        q=q,
        day=day,
        days=DAYS_OF_WEEK,
    )


@admin_bp.route("/courses/add", methods=["GET", "POST"])
@role_required(ROLE_ADMIN)
def add_course():
    """Create a new academic course."""
    form = CourseForm()
    _populate_course_form_choices(form)

    if form.validate_on_submit():
        try:
            course = course_service.create_course(
                code=form.code.data,
                title_en=form.title_en.data,
                title_fa=form.title_fa.data,
                description_en=form.description_en.data or "",
                description_fa=form.description_fa.data or "",
                credits=form.credits.data,
                instructor_id=form.instructor_id.data or None,
                day_of_week=form.day_of_week.data,
                start_time=form.start_time.data,
                end_time=form.end_time.data,
                capacity=form.capacity.data,
                tuition_fee=form.tuition_fee.data or 0,
                prerequisite_id=form.prerequisite_id.data or None,
                actor=current_user,
            )
            flash(t("admin.course_created", course=course.localized_title(get_locale())), "success")
            return redirect(url_for("admin.manage_courses"))
        except DomainError as exc:
            flash(t(exc.message_key, **exc.context), "danger")

    return render_template("admin/course_form.html", form=form, is_edit=False, course=None)


@admin_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@role_required(ROLE_ADMIN)
def edit_course(course_id: int):
    """Edit an existing course."""
    try:
        course, _ = course_service.get_course_detail(course_id)
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
        return redirect(url_for("admin.manage_courses"))

    form = CourseForm(obj=course)
    _populate_course_form_choices(form, exclude_course_id=course.id)
    if request.method == "GET":
        form.instructor_id.data = course.instructor_id or 0
        form.prerequisite_id.data = course.prerequisite_id or 0

    if form.validate_on_submit():
        try:
            updated = course_service.update_course(
                course.id,
                code=form.code.data,
                title_en=form.title_en.data,
                title_fa=form.title_fa.data,
                description_en=form.description_en.data or "",
                description_fa=form.description_fa.data or "",
                credits=form.credits.data,
                instructor_id=form.instructor_id.data or None,
                day_of_week=form.day_of_week.data,
                start_time=form.start_time.data,
                end_time=form.end_time.data,
                capacity=form.capacity.data,
                tuition_fee=form.tuition_fee.data or 0,
                prerequisite_id=form.prerequisite_id.data or None,
                actor=current_user,
            )
            flash(t("admin.course_updated", course=updated.localized_title(get_locale())), "success")
            return redirect(url_for("admin.manage_courses"))
        except DomainError as exc:
            flash(t(exc.message_key, **exc.context), "danger")

    return render_template("admin/course_form.html", form=form, is_edit=True, course=course)


@admin_bp.route("/courses/<int:course_id>/delete", methods=["POST"])
@role_required(ROLE_ADMIN)
def delete_course(course_id: int):
    """Delete a course and cascade its enrollments and material files."""
    try:
        deleted = course_service.delete_course(course_id, actor=current_user)
        flash(t("admin.course_deleted", course=deleted.localized_title(get_locale())), "success")
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
    return redirect(url_for("admin.manage_courses"))


@admin_bp.route("/users")
@role_required(ROLE_ADMIN)
def manage_users():
    """List all users with eager-loaded courses, creation form, and role controls."""
    users = auth_service.list_users_with_activity()
    create_form = AdminCreateUserForm()
    create_form.role.choices = [(r, format_role(r)) for r in VALID_ROLES]
    return render_template(
        "admin/manage_users.html",
        users=users,
        valid_roles=VALID_ROLES,
        create_form=create_form,
    )


@admin_bp.route("/users/add", methods=["POST"])
@role_required(ROLE_ADMIN)
def create_user():
    """Allow an administrator to directly provision a Student, Instructor, or Admin."""
    form = AdminCreateUserForm()
    form.role.choices = [(r, format_role(r)) for r in VALID_ROLES]
    if form.validate_on_submit():
        try:
            created = auth_service.create_user_by_admin(
                full_name=form.full_name.data,
                username=form.username.data,
                email=form.email.data,
                password=form.password.data,
                role=form.role.data,
                actor=current_user,
            )
            flash(
                t("admin.user_created", username=created.username, role=format_role(created.role)),
                "success",
            )
        except DomainError as exc:
            flash(t(exc.message_key, **exc.context), "danger")
    else:
        for _field, errs in form.errors.items():
            for err in errs:
                flash(err, "danger")
    return redirect(url_for("admin.manage_users"))


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@role_required(ROLE_ADMIN)
def update_user_role(user_id: int):
    """Update a user's RBAC role safely."""
    new_role = request.form.get("role", "").strip()
    try:
        updated = auth_service.update_user_role(user_id, new_role, actor=current_user)
        flash(
            t("admin.role_updated", username=updated.username, role=format_role(updated.role)),
            "success",
        )
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
    return redirect(url_for("admin.manage_users"))


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@role_required(ROLE_ADMIN)
def delete_user(user_id: int):
    """Delete a user safely (protects self-delete and last admin)."""
    try:
        deleted = auth_service.delete_user(user_id, actor=current_user)
        flash(t("admin.user_deleted", username=deleted.username), "success")
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
    return redirect(url_for("admin.manage_users"))


@admin_bp.route("/terms", methods=["GET", "POST"])
@role_required(ROLE_ADMIN)
def manage_terms():
    """List and create academic terms with active/registration controls."""
    form = AcademicTermForm()
    if form.validate_on_submit():
        try:
            term = term_service.create_term(
                code=form.code.data,
                name_en=form.name_en.data,
                name_fa=form.name_fa.data,
                is_active=bool(form.is_active.data),
                registration_open=bool(form.registration_open.data),
                actor=current_user,
            )
            flash(t("admin.term_created", term=term.localized_name(get_locale())), "success")
            return redirect(url_for("admin.manage_terms"))
        except DomainError as exc:
            flash(t(exc.message_key, **exc.context), "danger")

    terms = term_service.list_terms()
    return render_template("admin/manage_terms.html", terms=terms, form=form)


@admin_bp.route("/terms/<int:term_id>/activate", methods=["POST"])
@role_required(ROLE_ADMIN)
def activate_term(term_id: int):
    """Activate a semester term."""
    try:
        term = term_service.activate_term(term_id, actor=current_user)
        flash(t("admin.term_activated", term=term.localized_name(get_locale())), "success")
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
    return redirect(url_for("admin.manage_terms"))


@admin_bp.route("/terms/<int:term_id>/toggle-registration", methods=["POST"])
@role_required(ROLE_ADMIN)
def toggle_term_registration(term_id: int):
    """Open or close registration window for a term."""
    try:
        term = term_service.toggle_registration(term_id, actor=current_user)
        flash(t("admin.term_reg_toggled", term=term.localized_name(get_locale())), "info")
    except DomainError as exc:
        flash(t(exc.message_key, **exc.context), "danger")
    return redirect(url_for("admin.manage_terms"))


@admin_bp.route("/audit-logs")
@role_required(ROLE_ADMIN)
def audit_logs():
    """Display filterable, paginated immutable audit trail."""
    action = request.args.get("action", "").strip()
    page = request.args.get("page", 1, type=int)
    per_page = int(current_app.config.get("AUDIT_PER_PAGE", 20))
    pagination = audit_service.list_audit_logs(
        action=action or None, page=page, per_page=per_page
    )
    return render_template("admin/audit_logs.html", pagination=pagination, selected_action=action)
