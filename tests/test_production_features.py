"""Tests for v2.1 production features: AcademicTerm, Waitlist + Auto-Promotion, Notifications, AuditLog, CSP & Demo guard."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from courseapplication.exceptions import EnrollmentError
from courseapplication.extensions import db
from courseapplication.models import (
    PAYMENT_PAID,
    STATUS_ENROLLED,
    STATUS_PASSED,
    STATUS_WAITLISTED,
    AuditLog,
    Enrollment,
    Notification,
)
from courseapplication.services import (
    audit_service,
    enrollment_service,
    notification_service,
    term_service,
)
from tests.conftest import login


def test_academic_term_blocks_enrollment_when_registration_closed(client, app, seeded_data):
    """Courses belonging to a term with registration_open=False must reject enrollment."""
    with app.app_context():
        term = term_service.create_term(
            code="1405-1",
            name_en="Fall 2026",
            name_fa="پاییز ۱۴۰۵",
            is_active=True,
            registration_open=False,
            actor=seeded_data["admin"],
        )
        seeded_data["cs201"].term_id = term.id
        db.session.commit()

        with pytest.raises(EnrollmentError) as exc_info:
            enrollment_service.validate_enrollment(
                seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
            )
        assert exc_info.value.message_key == "errors.registration_closed"

    # Admin opens registration via UI route and enrollment succeeds
    login(client, "admin@guilan.ac.ir", "Admin@1234")
    assert client.get("/admin/terms").status_code == 200
    toggle_resp = client.post(f"/admin/terms/{term.id}/toggle-registration", follow_redirects=False)
    assert toggle_resp.status_code == 302

    with app.app_context():
        course = enrollment_service.validate_enrollment(
            seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
        )
        assert course.code == "CS201"


def test_waitlist_join_and_fifo_auto_promotion_with_notification(client, app, seeded_data):
    """When student1 drops a full course, waitlisted student2 is auto-promoted and notified."""
    with app.app_context():
        # Give student2 prerequisite CS101 passed so she is eligible for CS201 (capacity=1)
        db.session.add(
            Enrollment(
                student_id=seeded_data["student2"].id,
                course_id=seeded_data["cs101"].id,
                status=STATUS_PASSED,
                payment_status=PAYMENT_PAID,
                receipt_ref="GUP-SEED-S2",
            )
        )
        db.session.commit()

        # student1 takes the only seat in CS201
        enrollment_service.complete_enrollment(
            seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
        )

        # student2 joins the FIFO waitlist
        _, wl = enrollment_service.join_waitlist(
            seeded_data["student2"].id, seeded_data["cs201"].id, lang="en"
        )
        assert wl.status == STATUS_WAITLISTED

        # student1 drops CS201 -> triggers automatic FIFO promotion for student2
        enrollment_service.drop_course(seeded_data["student1"].id, seeded_data["cs201"].id)

        promoted = db.session.execute(
            select(Enrollment).where(
                Enrollment.student_id == seeded_data["student2"].id,
                Enrollment.course_id == seeded_data["cs201"].id,
            )
        ).scalar_one()
        assert promoted.status == STATUS_ENROLLED
        assert promoted.receipt_ref.startswith("GUP-WL-")

        # student2 received an unread bilingual promotion notification
        assert notification_service.get_unread_count(seeded_data["student2"].id) == 1
        notif = db.session.execute(
            select(Notification).where(Notification.user_id == seeded_data["student2"].id)
        ).scalar_one()
        assert notif.title_key == "notifications.waitlist_promoted_title"

        # Audit log recorded the promotion
        promo_log = db.session.execute(
            select(AuditLog).where(AuditLog.action == "enrollment.waitlist_promoted")
        ).scalar_one_or_none()
        assert promo_log is not None

    # Mark all read via POST /notifications/read-all
    login(client, "sara@guilan.ac.ir", "Student@1234")
    read_resp = client.post("/notifications/read-all", follow_redirects=False)
    assert read_resp.status_code == 302
    with app.app_context():
        assert notification_service.get_unread_count(seeded_data["student2"].id) == 0


def test_audit_logs_viewer_and_csp_header(client, app, seeded_data):
    """Admin can inspect filtered audit logs and responses include Content-Security-Policy."""
    with app.app_context():
        audit_service.record_event(
            action="course.created",
            target_type="course",
            target_id=seeded_data["cs101"].id,
            details="Test audit entry",
            actor=seeded_data["admin"],
            commit=True,
        )

    login(client, "admin@guilan.ac.ir", "Admin@1234")
    resp = client.get("/admin/audit-logs?action=course.created")
    assert resp.status_code == 200
    assert b"course.created" in resp.data
    assert "Content-Security-Policy" in resp.headers


def test_demo_accounts_hidden_when_flag_disabled(client, app):
    """When ENABLE_DEMO_ACCOUNTS is False (production), login hides demo credential cards."""
    app.config["ENABLE_DEMO_ACCOUNTS"] = False
    resp = client.get("/login")
    assert resp.status_code == 200
    assert b"data-demo-role" not in resp.data
