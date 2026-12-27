"""Authentication routes: student signup, login, CSRF-protected logout, and account."""

from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from courseapplication.exceptions import DomainError
from courseapplication.extensions import limiter
from courseapplication.forms import LoginForm, RegisterForm, UpdateProfileForm
from courseapplication.i18n import t
from courseapplication.models import ROLE_ADMIN, ROLE_INSTRUCTOR
from courseapplication.services import auth_service

auth_bp = Blueprint("auth", __name__)


def _default_landing_for(role: str) -> str:
    if role == ROLE_ADMIN:
        return url_for("admin.dashboard")
    if role == ROLE_INSTRUCTOR:
        return url_for("instructor.dashboard")
    return url_for("student.view_courses")


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def register():
    """Public registration endpoint creating student accounts only."""
    if current_user.is_authenticated:
        return redirect(_default_landing_for(current_user.role))

    form = RegisterForm()
    if form.validate_on_submit():
        try:
            auth_service.register_student(
                full_name=form.full_name.data,
                username=form.username.data,
                email=form.email.data,
                password=form.password.data,
            )
            flash(t("auth.registered_success"), "success")
            return redirect(url_for("auth.login"))
        except DomainError as exc:
            flash(t(exc.message_key, **exc.context), "danger")

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def login():
    """Authenticate an existing user with safe redirect validation."""
    if current_user.is_authenticated:
        return redirect(_default_landing_for(current_user.role))

    form = LoginForm()
    if form.validate_on_submit():
        try:
            user = auth_service.authenticate_user(
                email=form.email.data,
                password=form.password.data,
            )
            login_user(user, remember=form.remember.data)
            flash(t("auth.welcome_back", name=user.full_name), "success")
            next_page = request.args.get("next")
            if auth_service.is_safe_redirect_url(next_page):
                return redirect(next_page)
            return redirect(_default_landing_for(user.role))
        except DomainError as exc:
            flash(t(exc.message_key, **exc.context), "danger")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Sign out the current user via CSRF-protected POST request."""
    logout_user()
    flash(t("auth.logged_out"), "info")
    return redirect(url_for("core.index"))


@auth_bp.route("/account", methods=["GET", "POST"])
@login_required
def account():
    """View and update authenticated user's profile and password."""
    form = UpdateProfileForm(obj=current_user)
    if form.validate_on_submit():
        try:
            auth_service.update_profile(
                user=current_user,
                full_name=form.full_name.data,
                username=form.username.data,
                email=form.email.data,
                current_password=form.current_password.data,
                new_password=form.new_password.data,
            )
            flash(t("auth.profile_updated"), "success")
            return redirect(url_for("auth.account"))
        except DomainError as exc:
            flash(t(exc.message_key, **exc.context), "danger")

    return render_template("auth/account.html", form=form)
