"""Flask Application Factory for Guilan Course Portal (v2.1 Production)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from flask import Flask, Response, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user
from werkzeug.middleware.proxy_fix import ProxyFix

from config import config_by_name
from courseapplication.cli import register_cli
from courseapplication.extensions import csrf, db, limiter, login_manager, migrate
from courseapplication.i18n import init_i18n, t

_CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
    "font-src 'self' https://cdn.jsdelivr.net https://fonts.gstatic.com data:; "
    "img-src 'self' data: https:; "
    "frame-src 'self' https://www.youtube.com https://www.aparat.com; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'self';"
)


def _configure_logging(app: Flask) -> None:
    if app.config.get("TESTING"):
        return
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter("[%(asctime)s] %(levelname)s in %(module)s: %(message)s")
    )
    app.logger.setLevel(logging.INFO)
    if not app.logger.handlers:
        app.logger.addHandler(handler)


def _register_security_headers(app: Flask) -> None:
    @app.after_request
    def apply_security_headers(response: Response) -> Response:
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Content-Security-Policy", _CSP_POLICY)
        return response


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(403)
    def forbidden(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "forbidden", "message": t("errors.403_desc")}), 403
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "not_found", "message": t("errors.404_desc")}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(429)
    def rate_limited(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "rate_limited", "message": t("errors.rate_limited")}), 429
        flash(t("errors.rate_limited"), "warning")
        return redirect(request.referrer or url_for("core.index")), 429

    @app.errorhandler(500)
    def internal_error(_err):
        db.session.rollback()
        if request.path.startswith("/api/"):
            return jsonify({"error": "internal_server_error", "message": t("errors.500_desc")}), 500
        return render_template("errors/500.html"), 500


def _register_global_context(app: Flask) -> None:
    from courseapplication.services import notification_service, term_service

    @app.context_processor
    def inject_portal_globals() -> dict[str, Any]:
        unread_count = 0
        recent_notifications = []
        if current_user.is_authenticated:
            unread_count = notification_service.get_unread_count(current_user.id)
            recent_notifications = notification_service.list_recent_notifications(current_user.id, limit=6)
        return {
            "enable_demo_accounts": bool(app.config.get("ENABLE_DEMO_ACCOUNTS", False)),
            "active_term": term_service.get_active_term(),
            "unread_notifications_count": unread_count,
            "recent_notifications": recent_notifications,
        }


def create_app(config_name: str = "development") -> Flask:
    """Create and configure a Flask application instance."""
    app = Flask(__name__)
    config_cls = config_by_name.get(config_name, config_by_name["development"])
    app.config.from_object(config_cls)

    if app.config.get("TRUST_PROXY_HEADERS"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)  # type: ignore[method-assign]

    # Ensure instance & upload directories exist for SQLite and file storage
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"
    login_manager.localize_callback = lambda _msg: t("auth.login_required")

    # Initialize bilingual i18n
    init_i18n(app)

    # Import models so SQLAlchemy & Alembic discover all tables
    from courseapplication import models as _models  # noqa: F401

    # Register blueprints
    from courseapplication.blueprints import (
        admin_bp,
        api_bp,
        auth_bp,
        core_bp,
        instructor_bp,
        student_bp,
    )

    app.register_blueprint(core_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(instructor_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(api_bp)

    _configure_logging(app)
    _register_security_headers(app)
    _register_error_handlers(app)
    _register_global_context(app)
    register_cli(app)

    return app
