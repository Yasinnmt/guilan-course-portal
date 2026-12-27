"""AcademicTerm model for managing university semesters and registration windows."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from courseapplication.extensions import db

if TYPE_CHECKING:
    from courseapplication.models.course import Course


def _utcnow() -> datetime:
    return datetime.now(UTC)


class AcademicTerm(db.Model):
    """Represents a university semester (e.g., Fall 1405) with registration window control."""

    __tablename__ = "academic_terms"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(24), unique=True, index=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_fa: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    registration_open: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    courses: Mapped[list[Course]] = relationship("Course", back_populates="term")

    def localized_name(self, lang: str = "fa") -> str:
        if lang == "fa":
            return self.name_fa or self.name_en
        return self.name_en or self.name_fa

    def __repr__(self) -> str:
        return f"<AcademicTerm {self.code} active={self.is_active}>"
