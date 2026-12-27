"""Versioned JSON REST API (/api/v1) endpoint tests."""

from __future__ import annotations

from courseapplication.services import enrollment_service
from tests.conftest import login


def test_api_health(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
    assert payload["version"] == "2.1.0"


def test_api_courses_list_filter_and_detail(client, seeded_data):
    resp = client.get("/api/v1/courses?q=CS201&lang=en")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["pagination"]["total"] == 1
    item = data["items"][0]
    assert item["code"] == "CS201"
    assert item["title"] == "Data Structures"
    assert item["prerequisite"]["code"] == "CS101"

    detail = client.get(f"/api/v1/courses/{seeded_data['cs201'].id}?lang=fa")
    assert detail.status_code == 200
    assert detail.get_json()["title"] == "ساختمان داده‌ها"

    missing = client.get("/api/v1/courses/99999")
    assert missing.status_code == 404


def test_api_me_schedule_auth_and_payload(client, app, seeded_data):
    anon = client.get("/api/v1/me/schedule")
    assert anon.status_code == 401

    with app.app_context():
        enrollment_service.complete_enrollment(
            seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
        )

    login(client, "yasin@guilan.ac.ir", "Student@1234")
    resp = client.get("/api/v1/me/schedule?lang=en")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["user"]["username"] == "yasin"
    assert data["summary"]["total_courses"] == 1
    assert data["summary"]["total_credits"] == 3
    assert data["courses"][0]["code"] == "CS201"
