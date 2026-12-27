"""Bilingual In-App Notification model for waitlist promotions, grades, and materials."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from courseapplication.extensions import db


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Notification(db.Model):
    """User notification storing i18n keys and JSON parameters for dynamic bilingual rendering."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title_key: Mapped[str] = mapped_column(String(100), nullable=False)
    body_key: Mapped[str] = mapped_column(String(100), nullable=False)
    params_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    link_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )

    @property
    def params(self) -> dict[str, Any]:
        try:
            data = json.loads(self.params_json or "{}")
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}

    def __repr__(self) -> str:
        return f"<Notification user={self.user_id} read={self.is_read} key={self.title_key}>"
