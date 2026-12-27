"""Core public routes: home, about, and bilingual language switcher."""

from __future__ import annotations

from urllib.parse import urlparse

from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from courseapplication.i18n import set_locale
from courseapplication.services import analytics_service, auth_service, notification_service

core_bp = Blueprint("core", __name__)


@core_bp.route("/")
def index():
    """Render the home page with live academic stats."""
    stats = analytics_service.get_public_stats()
    return render_template("core/index.html", stats=stats)


@core_bp.route("/about")
def about():
    """Render the about and architecture overview page."""
    return render_template("core/about.html")


@core_bp.route("/set-lang/<lang>")
def set_language(lang: str):
    """Switch active UI language between Persian (fa) and English (en)."""
    set_locale(lang)
    next_url = request.args.get("next")
    if auth_service.is_safe_redirect_url(next_url):
        return redirect(next_url)

    if request.referrer:
        ref = urlparse(request.referrer)
        if ref.netloc == request.host and auth_service.is_safe_redirect_url(ref.path):
            target = f"{ref.path}?{ref.query}" if ref.query else ref.path
            return redirect(target)

    return redirect(url_for("core.index"))


@core_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_notifications_read():
    """Mark all unread notifications for the authenticated user as read."""
    notification_service.mark_all_read(current_user.id)
    if request.referrer:
        ref = urlparse(request.referrer)
        if ref.netloc == request.host and auth_service.is_safe_redirect_url(ref.path):
            target = f"{ref.path}?{ref.query}" if ref.query else ref.path
            return redirect(target)
    return redirect(url_for("core.index"))
