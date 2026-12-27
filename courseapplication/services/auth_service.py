"""Authentication, profile management, and safe admin user lifecycle services."""

from __future__ import annotations

from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from courseapplication.exceptions import NotFoundError, ValidationError
from courseapplication.extensions import db
from courseapplication.models import (
    ROLE_ADMIN,
    ROLE_INSTRUCTOR,
    ROLE_STUDENT,
    VALID_ROLES,
    Course,
    Enrollment,
    User,
)
from courseapplication.services import audit_service


def is_safe_redirect_url(target: str | None) -> bool:
    """Validate that a redirect URL is strictly a relative internal path."""
    if not target:
        return False
    if not target.startswith("/") or target.startswith("//") or target.startswith("/\\"):
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == ""


def register_student(full_name: str, username: str, email: str, password: str) -> User:
    """Create a new student account. Role is strictly hardcoded server-side."""
    norm_email = email.strip().lower()
    norm_username = username.strip()

    if db.session.execute(select(User).where(User.email == norm_email)).scalar_one_or_none():
        raise ValidationError("errors.email_taken")
    if db.session.execute(select(User).where(User.username == norm_username)).scalar_one_or_none():
        raise ValidationError("errors.username_taken")

    user = User(
        full_name=full_name.strip(),
        username=norm_username,
        email=norm_email,
        role=ROLE_STUDENT,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def create_user_by_admin(
    full_name: str,
    username: str,
    email: str,
    password: str,
    role: str,
    actor: User | None = None,
) -> User:
    """Create a user with an explicit RBAC role (admin-only operation)."""
    if role not in VALID_ROLES:
        raise ValidationError("errors.invalid_role")

    norm_email = email.strip().lower()
    norm_username = username.strip()

    if db.session.execute(select(User).where(User.email == norm_email)).scalar_one_or_none():
        raise ValidationError("errors.email_taken")
    if db.session.execute(select(User).where(User.username == norm_username)).scalar_one_or_none():
        raise ValidationError("errors.username_taken")

    user = User(
        full_name=full_name.strip(),
        username=norm_username,
        email=norm_email,
        role=role,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    audit_service.record_event(
        action="user.created",
        target_type="user",
        target_id=user.id,
        details=f"Provisioned {user.username} as {user.role}",
        actor=actor,
    )
    db.session.commit()
    return user


def authenticate_user(email: str, password: str) -> User:
    """Verify email and password, raising a generic error on mismatch."""
    norm_email = email.strip().lower()
    user = db.session.execute(select(User).where(User.email == norm_email)).scalar_one_or_none()
    if user is None or not user.check_password(password):
        raise ValidationError("errors.invalid_credentials")
    return user


def update_profile(
    user: User,
    full_name: str,
    username: str,
    email: str,
    current_password: str | None = None,
    new_password: str | None = None,
) -> User:
    """Update user profile details and optionally rotate password."""
    norm_email = email.strip().lower()
    norm_username = username.strip()

    existing_email = db.session.execute(
        select(User).where(User.email == norm_email, User.id != user.id)
    ).scalar_one_or_none()
    if existing_email:
        raise ValidationError("errors.email_taken")

    existing_username = db.session.execute(
        select(User).where(User.username == norm_username, User.id != user.id)
    ).scalar_one_or_none()
    if existing_username:
        raise ValidationError("errors.username_taken")

    if new_password:
        if not current_password or not user.check_password(current_password):
            raise ValidationError("errors.wrong_current_password")
        user.set_password(new_password)

    user.full_name = full_name.strip()
    user.username = norm_username
    user.email = norm_email
    db.session.commit()
    return user


def list_users_with_activity() -> list[User]:
    """Fetch all users with eager-loaded enrollments and taught courses (no N+1)."""
    stmt = (
        select(User)
        .options(
            selectinload(User.enrollments).joinedload(Enrollment.course),
            selectinload(User.taught_courses),
        )
        .order_by(User.created_at.desc())
    )
    return list(db.session.execute(stmt).scalars().all())


def _count_admins() -> int:
    return int(
        db.session.execute(select(func.count(User.id)).where(User.role == ROLE_ADMIN)).scalar_one()
    )


def update_user_role(target_user_id: int, new_role: str, actor: User) -> User:
    """Safely update a user's role while protecting self-demotion and the last admin."""
    if new_role not in VALID_ROLES:
        raise ValidationError("errors.invalid_role")

    target = db.session.get(User, target_user_id)
    if target is None:
        raise NotFoundError("errors.user_not_found")

    if target.id == actor.id and new_role != ROLE_ADMIN:
        raise ValidationError("errors.cannot_demote_self")

    if target.role == ROLE_ADMIN and new_role != ROLE_ADMIN and _count_admins() <= 1:
        raise ValidationError("errors.last_admin_protected")

    if target.role == ROLE_INSTRUCTOR and new_role != ROLE_INSTRUCTOR:
        taught = db.session.execute(
            select(Course).where(Course.instructor_id == target.id)
        ).scalars().all()
        for course in taught:
            course.instructor_id = None

    old_role = target.role
    target.role = new_role
    audit_service.record_event(
        action="user.role_updated",
        target_type="user",
        target_id=target.id,
        details=f"{target.username}: {old_role} -> {new_role}",
        actor=actor,
    )
    db.session.commit()
    return target


def delete_user(target_user_id: int, actor: User) -> User:
    """Safely delete a user while preventing self-deletion and last-admin removal."""
    target = db.session.get(User, target_user_id)
    if target is None:
        raise NotFoundError("errors.user_not_found")

    if target.id == actor.id:
        raise ValidationError("errors.cannot_delete_self")

    if target.role == ROLE_ADMIN and _count_admins() <= 1:
        raise ValidationError("errors.last_admin_protected")

    if target.role == ROLE_INSTRUCTOR:
        taught = db.session.execute(
            select(Course).where(Course.instructor_id == target.id)
        ).scalars().all()
        for course in taught:
            course.instructor_id = None

    audit_service.record_event(
        action="user.deleted",
        target_type="user",
        target_id=target.id,
        details=f"Deleted user {target.username} ({target.role})",
        actor=actor,
    )
    db.session.delete(target)
    db.session.commit()
    return target
