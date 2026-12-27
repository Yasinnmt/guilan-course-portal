"""User model and role constants."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from flask_login import UserMixin
from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from courseapplication.extensions import db, login_manager

if TYPE_CHECKING:
    from courseapplication.models.course import Course
    from courseapplication.models.enrollment import Enrollment

ROLE_ADMIN = "admin"
ROLE_INSTRUCTOR = "instructor"
ROLE_STUDENT = "student"
VALID_ROLES: tuple[str, ...] = (ROLE_STUDENT, ROLE_INSTRUCTOR, ROLE_ADMIN)


def _utcnow() -> datetime:
    return datetime.now(UTC)


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    """Load a user by primary key for Flask-Login using SQLAlchemy 2.0."""
    try:
        pk = int(user_id)
    except (TypeError, ValueError):
        return None
    return db.session.get(User, pk)


class User(db.Model, UserMixin):
    """Application user supporting student, instructor, and admin roles."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default=ROLE_STUDENT, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    enrollments: Mapped[list[Enrollment]] = relationship(
        "Enrollment",
        back_populates="student",
        cascade="all, delete-orphan",
    )
    taught_courses: Mapped[list[Course]] = relationship(
        "Course",
        back_populates="instructor",
    )

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN

    def is_instructor(self) -> bool:
        return self.role == ROLE_INSTRUCTOR

    def is_student(self) -> bool:
        return self.role == ROLE_STUDENT

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"
