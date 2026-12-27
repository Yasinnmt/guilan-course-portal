"""Course content CRUD, safe URL sanitization, and magic-byte file upload security."""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from flask import current_app
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from courseapplication.exceptions import AuthorizationError, NotFoundError, ValidationError
from courseapplication.extensions import db
from courseapplication.models import (
    CONTENT_FILE,
    CONTENT_TEXT,
    CONTENT_VIDEO,
    ROLE_ADMIN,
    ROLE_INSTRUCTOR,
    ROLE_STUDENT,
    STATUS_ENROLLED,
    STATUS_PASSED,
    VALID_CONTENT_TYPES,
    Course,
    CourseContent,
    Enrollment,
    User,
)
from courseapplication.services import notification_service

MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF-",),
    ".pptx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".docx": (b"PK\x03\x04", b"PK\x05\x06"),
    ".zip": (b"PK\x03\x04", b"PK\x05\x06"),
}

_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_APARAT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{3,20}$")


def validate_video_url(raw_url: str) -> str:
    """Validate that a video URL uses http/https with a non-empty host."""
    url = (raw_url or "").strip()
    if not url:
        raise ValidationError("errors.body_required")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationError("errors.invalid_url")
    return url


def to_embed_url(raw_url: str) -> str | None:
    """Convert trusted YouTube or Aparat watch URLs to safe iframe embed URLs."""
    parsed = urlparse((raw_url or "").strip())
    if parsed.scheme not in ("http", "https"):
        return None
    host = parsed.netloc.lower()

    if host in ("www.youtube.com", "youtube.com", "m.youtube.com"):
        if parsed.path == "/watch":
            vid = parse_qs(parsed.query).get("v", [""])[0]
            if _YOUTUBE_ID_RE.match(vid):
                return f"https://www.youtube.com/embed/{vid}"
        elif parsed.path.startswith("/embed/"):
            vid = parsed.path.removeprefix("/embed/").split("/")[0]
            if _YOUTUBE_ID_RE.match(vid):
                return f"https://www.youtube.com/embed/{vid}"
    elif host == "youtu.be":
        vid = parsed.path.lstrip("/").split("/")[0]
        if _YOUTUBE_ID_RE.match(vid):
            return f"https://www.youtube.com/embed/{vid}"
    elif host in ("www.aparat.com", "aparat.com") and parsed.path.startswith("/v/"):
        vid = parsed.path.removeprefix("/v/").split("/")[0]
        if _APARAT_ID_RE.match(vid):
            return f"https://www.aparat.com/video/video/embed/videohash/{vid}/vt/frame"

    return None


def _upload_dir() -> Path:
    folder = Path(current_app.config["UPLOAD_FOLDER"])
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def save_uploaded_file(file_storage: FileStorage | None) -> tuple[str, str]:
    """Validate extension and magic bytes, then save file with a UUID filename."""
    if file_storage is None or not file_storage.filename:
        raise ValidationError("errors.file_required")

    original = secure_filename(file_storage.filename)
    ext = Path(original).suffix.lower()
    allowed: frozenset[str] = current_app.config.get(
        "ALLOWED_EXTENSIONS", frozenset(MAGIC_SIGNATURES.keys())
    )
    if ext not in allowed or ext not in MAGIC_SIGNATURES:
        raise ValidationError("errors.invalid_file_type")

    stream = file_storage.stream
    stream.seek(0)
    header = stream.read(8)
    stream.seek(0)

    valid_headers = MAGIC_SIGNATURES[ext]
    if not any(header.startswith(sig) for sig in valid_headers):
        raise ValidationError("errors.invalid_file_signature")

    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = _upload_dir() / stored_name
    file_storage.save(dest)
    return stored_name, original


def remove_file_if_exists(stored_filename: str | None) -> None:
    """Safely delete a stored upload file from the upload folder if it exists."""
    if not stored_filename:
        return
    try:
        folder = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
        target = (folder / os.path.basename(stored_filename)).resolve()
        if target.parent == folder and target.is_file():
            target.unlink()
    except OSError:
        pass


def can_manage_course_content(actor: User, course: Course) -> bool:
    """Return True if actor is an admin or the course's assigned instructor."""
    if actor.role == ROLE_ADMIN:
        return True
    return actor.role == ROLE_INSTRUCTOR and course.instructor_id == actor.id


def can_view_course_content(actor: User, course: Course) -> bool:
    """Return True if actor can view/download materials for this course."""
    if can_manage_course_content(actor, course):
        return True
    if actor.role == ROLE_STUDENT:
        enrollment = db.session.execute(
            select(Enrollment).where(
                Enrollment.student_id == actor.id,
                Enrollment.course_id == course.id,
                Enrollment.status.in_((STATUS_ENROLLED, STATUS_PASSED)),
            )
        ).scalar_one_or_none()
        return enrollment is not None
    return False


def list_course_contents(course_id: int, actor: User) -> tuple[Course, list[CourseContent]]:
    """Return course and materials after checking view authorization."""
    course = db.session.execute(
        select(Course).options(joinedload(Course.instructor)).where(Course.id == course_id)
    ).scalar_one_or_none()
    if course is None:
        raise NotFoundError("errors.course_not_found")
    if not can_view_course_content(actor, course):
        raise AuthorizationError("errors.unauthorized_action")

    contents = list(
        db.session.execute(
            select(CourseContent)
            .where(CourseContent.course_id == course.id)
            .order_by(CourseContent.created_at.desc())
        ).scalars().all()
    )
    return course, contents


def create_content(
    *,
    course_id: int,
    actor: User,
    title: str,
    content_type: str,
    content_body: str | None = None,
    file_storage: FileStorage | None = None,
) -> CourseContent:
    """Create a validated course material item."""
    course = db.session.get(Course, course_id)
    if course is None:
        raise NotFoundError("errors.course_not_found")
    if not can_manage_course_content(actor, course):
        raise AuthorizationError("errors.unauthorized_action")
    if content_type not in VALID_CONTENT_TYPES:
        raise ValidationError("errors.invalid_file_type")

    stored_name: str | None = None
    original_name: str | None = None
    body = (content_body or "").strip()

    if content_type == CONTENT_TEXT:
        if not body:
            raise ValidationError("errors.body_required")
    elif content_type == CONTENT_VIDEO:
        body = validate_video_url(body)
    elif content_type == CONTENT_FILE:
        stored_name, original_name = save_uploaded_file(file_storage)

    content = CourseContent(
        course_id=course.id,
        title=title.strip(),
        content_type=content_type,
        content_body=body,
        file_path=stored_name,
        original_filename=original_name,
    )
    db.session.add(content)
    notification_service.notify_course_students(
        course_id=course.id,
        title_key="notifications.new_material_title",
        body_key="notifications.new_material_body",
        params={"title": content.title, "course": course.code},
        link_url=f"/student/courses/{course.id}/contents",
    )
    db.session.commit()
    return content


def update_content(
    *,
    content_id: int,
    actor: User,
    title: str,
    content_type: str,
    content_body: str | None = None,
    file_storage: FileStorage | None = None,
) -> CourseContent:
    """Update an existing course material item with ownership verification."""
    content = db.session.execute(
        select(CourseContent)
        .options(joinedload(CourseContent.course))
        .where(CourseContent.id == content_id)
    ).scalar_one_or_none()
    if content is None:
        raise NotFoundError("errors.content_not_found")
    if not can_manage_course_content(actor, content.course):
        raise AuthorizationError("errors.unauthorized_action")
    if content_type not in VALID_CONTENT_TYPES:
        raise ValidationError("errors.invalid_file_type")

    old_file_path = content.file_path
    body = (content_body or "").strip()

    if content_type == CONTENT_TEXT:
        if not body:
            raise ValidationError("errors.body_required")
        content.content_body = body
        content.file_path = None
        content.original_filename = None
    elif content_type == CONTENT_VIDEO:
        content.content_body = validate_video_url(body)
        content.file_path = None
        content.original_filename = None
    elif content_type == CONTENT_FILE:
        if file_storage and file_storage.filename:
            stored_name, original_name = save_uploaded_file(file_storage)
            content.file_path = stored_name
            content.original_filename = original_name
        elif not content.file_path:
            raise ValidationError("errors.file_required")
        content.content_body = body

    content.title = title.strip()
    content.content_type = content_type
    db.session.commit()

    if old_file_path and old_file_path != content.file_path:
        remove_file_if_exists(old_file_path)

    return content


def delete_content(content_id: int, actor: User) -> CourseContent:
    """Delete a course material item and remove its physical file from disk."""
    content = db.session.execute(
        select(CourseContent)
        .options(joinedload(CourseContent.course))
        .where(CourseContent.id == content_id)
    ).scalar_one_or_none()
    if content is None:
        raise NotFoundError("errors.content_not_found")
    if not can_manage_course_content(actor, content.course):
        raise AuthorizationError("errors.unauthorized_action")

    old_file_path = content.file_path
    db.session.delete(content)
    db.session.commit()
    remove_file_if_exists(old_file_path)
    return content


def get_authorized_download(content_id: int, actor: User) -> tuple[Path, str, str]:
    """Verify download authorization and return (upload_dir, stored_filename, download_name)."""
    content = db.session.execute(
        select(CourseContent)
        .options(joinedload(CourseContent.course))
        .where(CourseContent.id == content_id)
    ).scalar_one_or_none()
    if content is None:
        raise NotFoundError("errors.content_not_found")
    if not can_view_course_content(actor, content.course):
        raise AuthorizationError("errors.unauthorized_action")
    if content.content_type != CONTENT_FILE or not content.file_path:
        raise NotFoundError("errors.file_missing")

    folder = _upload_dir().resolve()
    safe_name = os.path.basename(content.file_path)
    full_path = (folder / safe_name).resolve()
    if full_path.parent != folder or not full_path.is_file():
        raise NotFoundError("errors.file_missing")

    return folder, safe_name, content.original_filename or safe_name
