"""Enrollment model tracking student registration lifecycle and payment."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from courseapplication.extensions import db

if TYPE_CHECKING:
    from courseapplication.models.course import Course
    from courseapplication.models.user import User

STATUS_ENROLLED = "enrolled"
STATUS_PASSED = "passed"
STATUS_DROPPED = "dropped"
STATUS_WAITLISTED = "waitlisted"
VALID_STATUSES: tuple[str, ...] = (
    STATUS_ENROLLED,
    STATUS_PASSED,
    STATUS_DROPPED,
    STATUS_WAITLISTED,
)

PAYMENT_PAID = "paid"
PAYMENT_SIMULATED = "simulated"


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Enrollment(db.Model):
    """Association entity linking students and courses with status and payment receipt."""

    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_student_course"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=STATUS_ENROLLED, index=True)
    payment_status: Mapped[str] = mapped_column(String(20), nullable=False, default=PAYMENT_SIMULATED)
    receipt_ref: Mapped[str | None] = mapped_column(String(40), nullable=True)
    registered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    student: Mapped[User] = relationship("User", back_populates="enrollments")
    course: Mapped[Course] = relationship("Course", back_populates="enrollments")

    def __repr__(self) -> str:
        return f"<Enrollment student={self.student_id} course={self.course_id} status={self.status}>"
