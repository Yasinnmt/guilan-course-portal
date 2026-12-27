"""Immutable Audit Log recording and paginated querying service."""

from __future__ import annotations

import math
from dataclasses import dataclass

from flask import has_request_context, request
from sqlalchemy import func, select

from courseapplication.extensions import db
from courseapplication.models import AuditLog, User


@dataclass(slots=True)
class PaginatedAuditLogs:
    """Paginated audit trail result set."""

    items: list[AuditLog]
    total: int
    page: int
    per_page: int
    pages: int
    available_actions: list[str]

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.pages


def record_event(
    *,
    action: str,
    target_type: str,
    target_id: str | int = "",
    details: str = "",
    actor: User | None = None,
    commit: bool = False,
) -> AuditLog:
    """Append an immutable audit log record to the current database transaction."""
    ip = ""
    if has_request_context():
        ip = (request.remote_addr or "")[:64]

    entry = AuditLog(
        actor_id=actor.id if actor is not None else None,
        actor_username=actor.username if actor is not None else "system",
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id != "" else "",
        ip_address=ip,
        details=details,
    )
    db.session.add(entry)
    if commit:
        db.session.commit()
    return entry


def list_audit_logs(
    *,
    action: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> PaginatedAuditLogs:
    """Return reverse-chronological paginated audit log entries with action filter."""
    page = max(1, page)
    per_page = max(1, min(100, per_page))

    base_stmt = select(AuditLog)
    if action and action.strip():
        base_stmt = base_stmt.where(AuditLog.action == action.strip())

    total = int(
        db.session.execute(select(func.count()).select_from(base_stmt.subquery())).scalar_one()
    )
    pages = max(1, math.ceil(total / per_page))
    page = min(page, pages)

    items = list(
        db.session.execute(
            base_stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
        ).scalars().all()
    )

    actions = list(
        db.session.execute(select(AuditLog.action).distinct().order_by(AuditLog.action.asc()))
        .scalars()
        .all()
    )

    return PaginatedAuditLogs(
        items=items,
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
        available_actions=actions,
    )
