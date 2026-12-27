"""Role-Based Access Control (RBAC) and admin safety guard tests."""

from __future__ import annotations

from courseapplication.extensions import db
from courseapplication.models import ROLE_ADMIN, ROLE_STUDENT, User
from tests.conftest import login


def test_guest_redirected_from_protected_routes(client, seeded_data):
    for path in ("/student/courses", "/student/schedule", "/instructor/dashboard", "/admin/dashboard"):
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 302
        assert "/login" in resp.headers["Location"]


def test_student_forbidden_from_admin_and_instructor_routes(client, seeded_data):
    login(client, "yasin@guilan.ac.ir", "Student@1234")
    for path in (
        "/admin/dashboard",
        "/admin/courses",
        "/admin/users",
        "/instructor/dashboard",
        f"/instructor/courses/{seeded_data['cs101'].id}/contents",
        f"/instructor/courses/{seeded_data['cs101'].id}/roster",
    ):
        resp = client.get(path)
        assert resp.status_code == 403


def test_instructor_cannot_manage_another_instructors_course(client, seeded_data):
    """Dr. Karimi (inst2) must receive 403 when accessing Dr. Rezaei's (inst1) course."""
    login(client, "karimi@guilan.ac.ir", "Inst@1234")
    cs101_id = seeded_data["cs101"].id
    assert client.get(f"/instructor/courses/{cs101_id}/roster").status_code == 403
    assert client.get(f"/instructor/courses/{cs101_id}/contents").status_code == 403
    assert client.get(f"/instructor/courses/{cs101_id}/contents/add").status_code == 403


def test_admin_cannot_delete_or_demote_self_or_last_admin(client, app, seeded_data):
    login(client, "admin@guilan.ac.ir", "Admin@1234")
    admin_id = seeded_data["admin"].id

    client.post(f"/admin/users/{admin_id}/delete", follow_redirects=True)
    client.post(f"/admin/users/{admin_id}/role", data={"role": ROLE_STUDENT}, follow_redirects=True)

    with app.app_context():
        admin = db.session.get(User, admin_id)
        assert admin is not None
        assert admin.role == ROLE_ADMIN


def test_security_headers_present(client):
    resp = client.get("/")
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "SAMEORIGIN"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
