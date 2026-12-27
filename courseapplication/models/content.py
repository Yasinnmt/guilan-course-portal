"""CourseContent model for lecture notes, video links, and uploaded files."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from courseapplication.extensions import db

if TYPE_CHECKING:
    from courseapplication.models.course import Course

CONTENT_TEXT = "text"
CONTENT_VIDEO = "video"
CONTENT_FILE = "file"
VALID_CONTENT_TYPES: tuple[str, ...] = (CONTENT_TEXT, CONTENT_VIDEO, CONTENT_FILE)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class CourseContent(db.Model):
    """Instructional resource attached to a course."""

    __tablename__ = "course_contents"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content_type: Mapped[str] = mapped_column(String(20), nullable=False, default=CONTENT_TEXT)
    content_body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    file_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    course: Mapped[Course] = relationship("Course", back_populates="contents")

    def __repr__(self) -> str:
        return f"<CourseContent {self.id} ({self.content_type}): {self.title}>"
