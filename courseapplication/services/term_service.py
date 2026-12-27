"""AcademicTerm lifecycle service (active term switching & registration windows)."""

from __future__ import annotations

from sqlalchemy import select, update

from courseapplication.exceptions import NotFoundError, ValidationError
from courseapplication.extensions import db
from courseapplication.models import AcademicTerm, User
from courseapplication.services import audit_service


def get_active_term() -> AcademicTerm | None:
    """Return the currently active academic term, if one exists."""
    return db.session.execute(
        select(AcademicTerm).where(AcademicTerm.is_active.is_(True))
    ).scalar_one_or_none()


def list_terms() -> list[AcademicTerm]:
    """Return all academic terms ordered newest/active first."""
    return list(
        db.session.execute(
            select(AcademicTerm).order_by(AcademicTerm.is_active.desc(), AcademicTerm.code.desc())
        ).scalars().all()
    )


def create_term(
    *,
    code: str,
    name_en: str,
    name_fa: str,
    is_active: bool = False,
    registration_open: bool = True,
    actor: User | None = None,
) -> AcademicTerm:
    """Create a new academic term, optionally activating it atomically."""
    norm_code = code.strip().upper()
    existing = db.session.execute(
        select(AcademicTerm).where(AcademicTerm.code == norm_code)
    ).scalar_one_or_none()
    if existing:
        raise ValidationError("errors.term_code_exists", code=norm_code)

    if is_active:
        db.session.execute(update(AcademicTerm).values(is_active=False))

    term = AcademicTerm(
        code=norm_code,
        name_en=name_en.strip(),
        name_fa=name_fa.strip(),
        is_active=is_active,
        registration_open=registration_open,
    )
    db.session.add(term)
    db.session.flush()
    audit_service.record_event(
        action="term.created",
        target_type="term",
        target_id=term.id,
        details=f"Created term {term.code} (active={term.is_active})",
        actor=actor,
    )
    db.session.commit()
    return term


def activate_term(term_id: int, actor: User | None = None) -> AcademicTerm:
    """Set a single term as active and archive all other terms."""
    term = db.session.get(AcademicTerm, term_id)
    if term is None:
        raise NotFoundError("errors.term_not_found")

    db.session.execute(update(AcademicTerm).values(is_active=False))
    term.is_active = True
    audit_service.record_event(
        action="term.activated",
        target_type="term",
        target_id=term.id,
        details=f"Activated term {term.code}",
        actor=actor,
    )
    db.session.commit()
    return term


def toggle_registration(term_id: int, actor: User | None = None) -> AcademicTerm:
    """Open or close the course registration window for a term."""
    term = db.session.get(AcademicTerm, term_id)
    if term is None:
        raise NotFoundError("errors.term_not_found")

    term.registration_open = not term.registration_open
    audit_service.record_event(
        action="term.registration_toggled",
        target_type="term",
        target_id=term.id,
        details=f"Term {term.code} registration_open={term.registration_open}",
        actor=actor,
    )
    db.session.commit()
    return term
