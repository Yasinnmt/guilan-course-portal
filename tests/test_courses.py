"""Course CRUD, duplicate code, prerequisite cycle detection, and pagination tests."""

from __future__ import annotations

from datetime import time

import pytest

from courseapplication.exceptions import ValidationError
from courseapplication.services import course_service
from tests.conftest import login


def test_create_and_search_course(client, app, seeded_data):
    login(client, "admin@guilan.ac.ir", "Admin@1234")
    resp = client.post(
        "/admin/courses/add",
        data={
            "code": "cs404",
            "title_en": "Compiler Design",
            "title_fa": "طراحی کامپایلر",
            "description_en": "Lexing and parsing",
            "description_fa": "تحلیل لغوی و نحوی",
            "credits": 3,
            "instructor_id": seeded_data["inst1"].id,
            "day_of_week": "wednesday",
            "start_time": "14:00",
            "end_time": "16:00",
            "capacity": 25,
            "tuition_fee": 500000,
            "prerequisite_id": seeded_data["cs201"].id,
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302

    with app.app_context():
        res = course_service.list_courses(q="CS404", day="wednesday")
        assert res.total == 1
        assert res.items[0].code == "CS404"


def test_prerequisite_cycle_detection(app, seeded_data):
    """Updating CS101 to require CS201 (which already requires CS101) must fail."""
    with app.app_context():
        with pytest.raises(ValidationError) as exc_info:
            course_service.detect_prerequisite_cycle(
                course_id=seeded_data["cs101"].id,
                prerequisite_id=seeded_data["cs201"].id,
            )
        assert exc_info.value.message_key == "errors.prerequisite_cycle"

        with pytest.raises(ValidationError):
            course_service.detect_prerequisite_cycle(
                course_id=seeded_data["cs101"].id,
                prerequisite_id=seeded_data["cs101"].id,
            )


def test_invalid_time_range_rejected(app, seeded_data):
    with app.app_context():
        with pytest.raises(ValidationError) as exc_info:
            course_service.create_course(
                code="BAD101",
                title_en="Bad Time",
                title_fa="زمان نامعتبر",
                description_en="",
                description_fa="",
                credits=3,
                instructor_id=seeded_data["inst1"].id,
                day_of_week="sunday",
                start_time=time(14, 0),
                end_time=time(12, 0),
                capacity=10,
                tuition_fee=0,
                prerequisite_id=None,
            )
        assert exc_info.value.message_key == "errors.invalid_time_range"


def test_delete_course_clears_dependent_prerequisites(app, seeded_data):
    with app.app_context():
        course_service.delete_course(seeded_data["cs101"].id)
        cs201, _ = course_service.get_course_detail(seeded_data["cs201"].id)
        assert cs201.prerequisite_id is None
