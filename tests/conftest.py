"""Shared pytest fixtures for isolated in-memory SQLite testing."""

from __future__ import annotations

from datetime import time
from pathlib import Path

import pytest

from courseapplication import create_app
from courseapplication.extensions import db as _db
from courseapplication.models import (
    PAYMENT_PAID,
    ROLE_ADMIN,
    ROLE_INSTRUCTOR,
    ROLE_STUDENT,
    STATUS_PASSED,
    Course,
    Enrollment,
    User,
)


@pytest.fixture()
def app(tmp_path: Path):
    """Create an isolated Flask app configured for testing with a temp upload folder."""
    flask_app = create_app("testing")
    flask_app.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    Path(flask_app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    with flask_app.app_context():
        _db.create_all()
        yield flask_app
        _db.session.remove()
        _db.drop_all()
        _db.engine.dispose()


@pytest.fixture()
def client(app):
    """Return a Flask test client."""
    return app.test_client()


@pytest.fixture()
def seeded_data(app):
    """Create standard admin, two instructors, two students, and sample courses."""
    admin = User(
        full_name="System Admin",
        username="admin",
        email="admin@guilan.ac.ir",
        role=ROLE_ADMIN,
    )
    admin.set_password("Admin@1234")

    inst1 = User(
        full_name="Dr. Rezaei",
        username="dr_rezaei",
        email="rezaei@guilan.ac.ir",
        role=ROLE_INSTRUCTOR,
    )
    inst1.set_password("Inst@1234")

    inst2 = User(
        full_name="Dr. Karimi",
        username="dr_karimi",
        email="karimi@guilan.ac.ir",
        role=ROLE_INSTRUCTOR,
    )
    inst2.set_password("Inst@1234")

    student1 = User(
        full_name="Yasin Nemati",
        username="yasin",
        email="yasin@guilan.ac.ir",
        role=ROLE_STUDENT,
    )
    student1.set_password("Student@1234")

    student2 = User(
        full_name="Sara Mohammadi",
        username="sara",
        email="sara@guilan.ac.ir",
        role=ROLE_STUDENT,
    )
    student2.set_password("Student@1234")

    _db.session.add_all([admin, inst1, inst2, student1, student2])
    _db.session.flush()

    cs101 = Course(
        code="CS101",
        title_en="Fundamentals of Programming",
        title_fa="مبانی برنامه‌نویسی",
        description_en="Intro to Python",
        description_fa="آشنایی با پایتون",
        credits=3,
        instructor_id=inst1.id,
        day_of_week="saturday",
        start_time=time(8, 30),
        end_time=time(10, 30),
        capacity=2,
        tuition_fee=450000,
    )
    _db.session.add(cs101)
    _db.session.flush()

    cs201 = Course(
        code="CS201",
        title_en="Data Structures",
        title_fa="ساختمان داده‌ها",
        description_en="Trees and graphs",
        description_fa="درخت‌ها و گراف‌ها",
        credits=3,
        instructor_id=inst1.id,
        day_of_week="saturday",
        start_time=time(10, 30),
        end_time=time(12, 30),
        capacity=1,
        tuition_fee=550000,
        prerequisite_id=cs101.id,
    )
    cs202 = Course(
        code="CS202",
        title_en="Overlapping Course",
        title_fa="درس متداخل",
        description_en="Conflicts with CS201",
        description_fa="دارای تداخل با ساختمان داده",
        credits=3,
        instructor_id=inst2.id,
        day_of_week="saturday",
        start_time=time(11, 30),
        end_time=time(13, 30),
        capacity=10,
        tuition_fee=500000,
    )
    _db.session.add_all([cs201, cs202])
    _db.session.flush()

    # student1 has passed CS101
    passed_reg = Enrollment(
        student_id=student1.id,
        course_id=cs101.id,
        status=STATUS_PASSED,
        payment_status=PAYMENT_PAID,
        receipt_ref="GUP-TEST-001",
    )
    _db.session.add(passed_reg)
    _db.session.commit()

    return {
        "admin": admin,
        "inst1": inst1,
        "inst2": inst2,
        "student1": student1,
        "student2": student2,
        "cs101": cs101,
        "cs201": cs201,
        "cs202": cs202,
    }


def login(client, email: str, password: str):
    """Helper to sign in a user via POST /login."""
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )
