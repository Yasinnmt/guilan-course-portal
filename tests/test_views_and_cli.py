"""End-to-end SSR template rendering, instructor/admin workflows, and CLI seed tests."""

from __future__ import annotations

import io

from sqlalchemy import select

from courseapplication.extensions import db
from courseapplication.models import (
    ROLE_INSTRUCTOR,
    STATUS_PASSED,
    Course,
    CourseContent,
    Enrollment,
    User,
)
from tests.conftest import login


def test_admin_dashboard_course_edit_delete_and_user_management(client, app, seeded_data):
    login(client, "admin@guilan.ac.ir", "Admin@1234")

    # Dashboard & list pages render cleanly
    assert client.get("/admin/dashboard").status_code == 200
    assert client.get("/admin/courses?q=CS&day=saturday").status_code == 200
    assert client.get("/admin/users").status_code == 200

    # Edit course
    cs202_id = seeded_data["cs202"].id
    assert client.get(f"/admin/courses/{cs202_id}/edit").status_code == 200
    edit_resp = client.post(
        f"/admin/courses/{cs202_id}/edit",
        data={
            "code": "CS202",
            "title_en": "Updated Algorithms",
            "title_fa": "الگوریتم‌های به‌روزشده",
            "description_en": "Updated desc",
            "description_fa": "توضیح جدید",
            "credits": 3,
            "instructor_id": seeded_data["inst2"].id,
            "day_of_week": "tuesday",
            "start_time": "14:00",
            "end_time": "16:00",
            "capacity": 20,
            "tuition_fee": 500000,
            "prerequisite_id": 0,
        },
        follow_redirects=False,
    )
    assert edit_resp.status_code == 302

    # Admin provisions a new instructor directly from /admin/users/add
    create_resp = client.post(
        "/admin/users/add",
        data={
            "full_name": "Dr. New Faculty",
            "username": "dr_new",
            "email": "newfaculty@guilan.ac.ir",
            "password": "Faculty@1234",
            "role": ROLE_INSTRUCTOR,
        },
        follow_redirects=False,
    )
    assert create_resp.status_code == 302
    with app.app_context():
        created = db.session.execute(
            select(User).where(User.username == "dr_new")
        ).scalar_one()
        assert created.role == ROLE_INSTRUCTOR

    # Promote student2 to instructor and then delete
    s2_id = seeded_data["student2"].id
    role_resp = client.post(
        f"/admin/users/{s2_id}/role",
        data={"role": ROLE_INSTRUCTOR},
        follow_redirects=False,
    )
    assert role_resp.status_code == 302
    with app.app_context():
        assert db.session.get(User, s2_id).role == ROLE_INSTRUCTOR

    del_user_resp = client.post(f"/admin/users/{s2_id}/delete", follow_redirects=False)
    assert del_user_resp.status_code == 302
    with app.app_context():
        assert db.session.get(User, s2_id) is None

    # Delete course
    del_course_resp = client.post(f"/admin/courses/{cs202_id}/delete", follow_redirects=False)
    assert del_course_resp.status_code == 302
    with app.app_context():
        assert db.session.get(Course, cs202_id) is None


def test_instructor_dashboard_roster_grading_and_content_crud(client, app, seeded_data):
    login(client, "rezaei@guilan.ac.ir", "Inst@1234")
    cs101_id = seeded_data["cs101"].id

    # Dashboard, .ics export, roster, and contents page render
    assert client.get("/instructor/dashboard").status_code == 200
    assert client.get("/instructor/schedule.ics").status_code == 200
    assert client.get(f"/instructor/courses/{cs101_id}/roster").status_code == 200
    assert client.get(f"/instructor/courses/{cs101_id}/contents").status_code == 200

    # Add text content
    assert client.get(f"/instructor/courses/{cs101_id}/contents/add").status_code == 200
    add_resp = client.post(
        f"/instructor/courses/{cs101_id}/contents/add",
        data={
            "title": "Week 1 Notes",
            "content_type": "text",
            "content_body": "Read chapters 1 and 2.",
        },
        follow_redirects=False,
    )
    assert add_resp.status_code == 302

    with app.app_context():
        item = db.session.execute(
            select(CourseContent).where(CourseContent.title == "Week 1 Notes")
        ).scalar_one()
        content_id = item.id

    # Edit text content into a valid PDF upload
    assert client.get(f"/instructor/courses/{cs101_id}/contents/{content_id}/edit").status_code == 200
    edit_resp = client.post(
        f"/instructor/courses/{cs101_id}/contents/{content_id}/edit",
        data={
            "title": "Week 1 PDF",
            "content_type": "file",
            "content_body": "",
            "file": (io.BytesIO(b"%PDF-1.5\nhello\n%%EOF"), "week1.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=False,
    )
    assert edit_resp.status_code == 302

    # Delete content via POST
    del_resp = client.post(
        f"/instructor/courses/{cs101_id}/contents/{content_id}/delete",
        follow_redirects=False,
    )
    assert del_resp.status_code == 302
    with app.app_context():
        assert db.session.get(CourseContent, content_id) is None

    # Toggle enrollment status via instructor roster
    with app.app_context():
        enr = db.session.execute(
            select(Enrollment).where(Enrollment.course_id == cs101_id)
        ).scalar_one()
        enr_id = enr.id

    status_resp = client.post(
        f"/instructor/enrollments/{enr_id}/status",
        data={"status": STATUS_PASSED},
        follow_redirects=False,
    )
    assert status_resp.status_code == 302


def test_student_views_and_drop_http_flow(client, seeded_data):
    login(client, "yasin@guilan.ac.ir", "Student@1234")
    cs101_id = seeded_data["cs101"].id
    cs201_id = seeded_data["cs201"].id

    assert client.get("/student/courses?q=CS&day=saturday").status_code == 200
    assert client.get("/student/schedule").status_code == 200
    assert client.get(f"/student/courses/{cs101_id}/contents").status_code == 200
    assert client.get("/about").status_code == 200
    assert client.get("/nonexistent-page-404").status_code == 404

    # Enroll via payment and then drop via POST
    client.post(f"/student/register/{cs201_id}")
    assert client.get("/student/payment").status_code == 200
    client.post("/student/payment", data={"result": "success"})
    assert client.get("/student/schedule").status_code == 200

    drop_resp = client.post(f"/student/drop/{cs201_id}", follow_redirects=False)
    assert drop_resp.status_code == 302


def test_cli_seed_command_populates_demo_data(app):
    runner = app.test_cli_runner()
    res = runner.invoke(args=["seed", "--reset"])
    assert res.exit_code == 0
    assert "seeded successfully" in res.output.lower()

    # Running seed twice is idempotent
    res2 = runner.invoke(args=["seed"])
    assert res2.exit_code == 0
    assert "already seeded" in res2.output.lower()
