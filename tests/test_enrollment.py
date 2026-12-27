"""Enrollment business rule tests: prereqs, overlaps, capacity, credit cap, drop & re-enroll."""

from __future__ import annotations

from datetime import time

import pytest

from courseapplication.exceptions import EnrollmentError
from courseapplication.extensions import db
from courseapplication.models import STATUS_DROPPED, STATUS_ENROLLED, Course
from courseapplication.services import enrollment_service
from tests.conftest import login


def test_prerequisite_enforced_for_unprepared_student(app, seeded_data):
    """Sara has NOT passed CS101 so she cannot enroll in CS201."""
    with app.app_context():
        with pytest.raises(EnrollmentError) as exc_info:
            enrollment_service.validate_enrollment(
                seeded_data["student2"].id, seeded_data["cs201"].id, lang="en"
            )
        assert exc_info.value.message_key == "errors.prerequisite_not_met"


def test_full_enrollment_and_capacity_enforcement(app, seeded_data):
    """Yasin (passed CS101) enrolls in CS201 (capacity=1); course becomes full."""
    with app.app_context():
        enr = enrollment_service.complete_enrollment(
            seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
        )
        assert enr.status == STATUS_ENROLLED
        assert enr.receipt_ref is not None

        # Duplicate enrollment rejected
        with pytest.raises(EnrollmentError) as dup_exc:
            enrollment_service.validate_enrollment(
                seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
            )
        assert dup_exc.value.message_key == "errors.already_enrolled"

        # Another student hits capacity limit
        with pytest.raises(EnrollmentError) as cap_exc:
            enrollment_service.validate_enrollment(
                seeded_data["student2"].id, seeded_data["cs201"].id, lang="en"
            )
        assert cap_exc.value.message_key == "errors.course_full"


def test_time_conflict_detection(app, seeded_data):
    """CS201 (Sat 10:30-12:30) conflicts with CS202 (Sat 11:30-13:30)."""
    with app.app_context():
        enrollment_service.complete_enrollment(
            seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
        )
        with pytest.raises(EnrollmentError) as exc_info:
            enrollment_service.validate_enrollment(
                seeded_data["student1"].id, seeded_data["cs202"].id, lang="en"
            )
        assert exc_info.value.message_key == "errors.time_conflict"


def test_credit_limit_cap_enforced(app, seeded_data):
    """Enrolling beyond MAX_CREDITS_PER_TERM must raise credit_limit_exceeded."""
    app.config["MAX_CREDITS_PER_TERM"] = 4
    with app.app_context():
        enrollment_service.complete_enrollment(
            seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
        )
        extra = Course(
            code="CS299",
            title_en="Extra Course",
            title_fa="درس اضافه",
            credits=3,
            instructor_id=seeded_data["inst1"].id,
            day_of_week="thursday",
            start_time=time(10, 0),
            end_time=time(12, 0),
            capacity=10,
            tuition_fee=0,
        )
        db.session.add(extra)
        db.session.commit()

        with pytest.raises(EnrollmentError) as exc_info:
            enrollment_service.validate_enrollment(seeded_data["student1"].id, extra.id, lang="en")
        assert exc_info.value.message_key == "errors.credit_limit_exceeded"


def test_drop_and_reenroll_lifecycle_and_passed_protection(app, seeded_data):
    """Students can drop active courses and re-enroll cleanly, but cannot drop passed courses."""
    with app.app_context():
        # Cannot drop passed course (CS101)
        with pytest.raises(EnrollmentError) as exc_info:
            enrollment_service.drop_course(seeded_data["student1"].id, seeded_data["cs101"].id)
        assert exc_info.value.message_key == "errors.cannot_drop_passed"

        # Enroll -> Drop -> Re-enroll without UniqueConstraint crash
        enrollment_service.complete_enrollment(
            seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
        )
        enrollment_service.drop_course(seeded_data["student1"].id, seeded_data["cs201"].id)
        assert enrollment_service.get_active_enrolled_count(seeded_data["cs201"].id) == 0

        reenrolled = enrollment_service.complete_enrollment(
            seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
        )
        assert reenrolled.status == STATUS_ENROLLED
        assert enrollment_service.get_active_enrolled_count(seeded_data["cs201"].id) == 1
        assert STATUS_DROPPED != reenrolled.status


def test_student_payment_http_flow(client, seeded_data):
    login(client, "yasin@guilan.ac.ir", "Student@1234")
    cs201_id = seeded_data["cs201"].id

    reg_resp = client.post(f"/student/register/{cs201_id}", follow_redirects=False)
    assert reg_resp.status_code == 302
    assert "/student/payment" in reg_resp.headers["Location"]

    pay_resp = client.post(
        "/student/payment",
        data={"result": "success"},
        follow_redirects=False,
    )
    assert pay_resp.status_code == 302
    assert "/student/schedule" in pay_resp.headers["Location"]
