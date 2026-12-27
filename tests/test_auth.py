"""Authentication, privilege escalation prevention, open-redirect, and profile tests."""

from __future__ import annotations

from sqlalchemy import select

from courseapplication.extensions import db
from courseapplication.models import ROLE_STUDENT, User
from courseapplication.services import auth_service
from tests.conftest import login


def test_public_registration_ignores_role_escalation(client, app):
    """Public signup must strictly create a student even if `role=admin` is injected."""
    resp = client.post(
        "/register",
        data={
            "full_name": "Attacker User",
            "username": "attacker",
            "email": "attacker@guilan.ac.ir",
            "password": "Password@123",
            "pass_confirm": "Password@123",
            "role": "admin",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    with app.app_context():
        user = db.session.execute(
            select(User).where(User.email == "attacker@guilan.ac.ir")
        ).scalar_one()
        assert user.role == ROLE_STUDENT


def test_open_redirect_protection_on_login(client, seeded_data):
    """Login must reject protocol-relative or external `next` URLs."""
    assert auth_service.is_safe_redirect_url("/student/courses") is True
    assert auth_service.is_safe_redirect_url("//evil.com/phish") is False
    assert auth_service.is_safe_redirect_url("https://evil.com") is False
    assert auth_service.is_safe_redirect_url("/\\evil.com") is False

    resp = client.post(
        "/login?next=//evil.com/phish",
        data={"email": "yasin@guilan.ac.ir", "password": "Student@1234"},
        follow_redirects=False,
    )
    assert resp.status_code == 302
    assert "evil.com" not in resp.headers["Location"]
    assert resp.headers["Location"].endswith("/student/courses")


def test_login_invalid_credentials_rejected(client, seeded_data):
    resp = client.post(
        "/login",
        data={"email": "yasin@guilan.ac.ir", "password": "WrongPassword!"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"login" in resp.data.lower() or b"\xd9\x88\xd8\xb1\xd9\x88\xd8\xaf" in resp.data


def test_logout_requires_post(client, seeded_data):
    login(client, "yasin@guilan.ac.ir", "Student@1234")
    get_resp = client.get("/logout")
    assert get_resp.status_code == 405
    post_resp = client.post("/logout", follow_redirects=False)
    assert post_resp.status_code == 302


def test_profile_and_password_update(client, app, seeded_data):
    login(client, "yasin@guilan.ac.ir", "Student@1234")

    # Wrong current password fails
    resp_bad = client.post(
        "/account",
        data={
            "full_name": "Yasin Updated",
            "username": "yasin",
            "email": "yasin@guilan.ac.ir",
            "current_password": "WrongPassword",
            "new_password": "NewPassword@99",
        },
        follow_redirects=True,
    )
    assert resp_bad.status_code == 200

    # Correct current password succeeds
    resp_ok = client.post(
        "/account",
        data={
            "full_name": "Yasin Updated",
            "username": "yasin",
            "email": "yasin@guilan.ac.ir",
            "current_password": "Student@1234",
            "new_password": "NewPassword@99",
        },
        follow_redirects=False,
    )
    assert resp_ok.status_code == 302
    with app.app_context():
        user = db.session.execute(select(User).where(User.username == "yasin")).scalar_one()
        assert user.full_name == "Yasin Updated"
        assert user.check_password("NewPassword@99") is True
