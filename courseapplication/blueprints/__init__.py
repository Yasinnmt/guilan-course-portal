"""Blueprint package exports."""

from courseapplication.blueprints.admin import admin_bp
from courseapplication.blueprints.api import api_bp
from courseapplication.blueprints.auth import auth_bp
from courseapplication.blueprints.core import core_bp
from courseapplication.blueprints.instructor import instructor_bp
from courseapplication.blueprints.student import student_bp

__all__ = [
    "admin_bp",
    "api_bp",
    "auth_bp",
    "core_bp",
    "instructor_bp",
    "student_bp",
]
