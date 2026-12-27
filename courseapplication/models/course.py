"""Course model with bilingual metadata, schedule times, and prerequisites."""

from __future__ import annotations

from datetime import UTC, datetime, time
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from courseapplication.extensions import db

if TYPE_CHECKING:
    from courseapplication.models.content import CourseContent
    from courseapplication.models.enrollment import Enrollment
    from courseapplication.models.term import AcademicTerm
    from courseapplication.models.user import User

DAYS_OF_WEEK: tuple[str, ...] = (
    "saturday",
    "sunday",
    "monday",
    "tuesday",
    "wednesday",
    "thursday",
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Course(db.Model):
    """Academic course offering with schedule, capacity, credits, and prerequisite."""

    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True, nullable=False)
    title_en: Mapped[str] = mapped_column(String(120), nullable=False)
    title_fa: Mapped[str] = mapped_column(String(120), nullable=False)
    description_en: Mapped[str] = mapped_column(Text, default="", nullable=False)
    description_fa: Mapped[str] = mapped_column(Text, default="", nullable=False)
    credits: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    instructor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    day_of_week: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    tuition_fee: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    prerequisite_id: Mapped[int | None] = mapped_column(
        ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
    )
    term_id: Mapped[int | None] = mapped_column(
        ForeignKey("academic_terms.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    instructor: Mapped[User | None] = relationship("User", back_populates="taught_courses")
    term: Mapped[AcademicTerm | None] = relationship("AcademicTerm", back_populates="courses")
    prerequisite: Mapped[Course | None] = relationship(
        "Course",
        remote_side="Course.id",
        foreign_keys=[prerequisite_id],
    )
    enrollments: Mapped[list[Enrollment]] = relationship(
        "Enrollment",
        back_populates="course",
        cascade="all, delete-orphan",
    )
    contents: Mapped[list[CourseContent]] = relationship(
        "CourseContent",
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="CourseContent.created_at.desc()",
    )

    def localized_title(self, lang: str = "fa") -> str:
        """Return localized course title with graceful fallback."""
        if lang == "fa":
            return self.title_fa or self.title_en
        return self.title_en or self.title_fa

    def localized_description(self, lang: str = "fa") -> str:
        """Return localized course description with graceful fallback."""
        if lang == "fa":
            return self.description_fa or self.description_en
        return self.description_en or self.description_fa

    @property
    def time_range_str(self) -> str:
        return f"{self.start_time.strftime('%H:%M')}–{self.end_time.strftime('%H:%M')}"

    @property
    def duration_hours(self) -> float:
        start_mins = self.start_time.hour * 60 + self.start_time.minute
        end_mins = self.end_time.hour * 60 + self.end_time.minute
        return max(0.0, round((end_mins - start_mins) / 60.0, 2))

    def __repr__(self) -> str:
        return f"<Course {self.code}: {self.title_en}>"
