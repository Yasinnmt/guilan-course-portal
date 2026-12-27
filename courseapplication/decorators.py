"""Role-based access control decorators."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import abort, jsonify, request
from flask_login import current_user, login_required


def role_required(*allowed_roles: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Require an authenticated user whose role is in `allowed_roles`."""

    def decorator(view_func: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view_func)
        @login_required
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if not current_user.is_authenticated or current_user.role not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "forbidden", "message": "Insufficient permissions."}), 403
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped

    return decorator
