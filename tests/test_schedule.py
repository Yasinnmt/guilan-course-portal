"""Weekly timetable calculation and RFC 5545 .ics export tests."""

from __future__ import annotations

from courseapplication.services import enrollment_service, schedule_service
from tests.conftest import login


def test_timetable_hours_and_credits_accuracy(app, seeded_data):
    with app.app_context():
        courses = [seeded_data["cs101"], seeded_data["cs201"]]
        timetable = schedule_service.build_weekly_timetable(courses)
        assert timetable["total_courses"] == 2
        assert timetable["total_credits"] == 6
        assert timetable["total_hours"] == 4.0
        assert len(timetable["schedule_by_day"]["saturday"]) == 2


def test_ics_export_endpoint_returns_valid_icalendar(client, app, seeded_data):
    with app.app_context():
        enrollment_service.complete_enrollment(
            seeded_data["student1"].id, seeded_data["cs201"].id, lang="en"
        )

    login(client, "yasin@guilan.ac.ir", "Student@1234")
    resp = client.get("/student/schedule.ics")
    assert resp.status_code == 200
    assert "text/calendar" in resp.content_type
    body = resp.data.decode("utf-8")
    assert "BEGIN:VCALENDAR" in body
    assert "BEGIN:VEVENT" in body
    assert "RRULE:FREQ=WEEKLY;COUNT=16" in body
    assert "CS201" in body
    assert "END:VCALENDAR" in body
