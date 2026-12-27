"""Weekly timetable builder, exact weekly hours calculator, and RFC 5545 .ics exporter."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from typing import Any

from courseapplication.models import DAYS_OF_WEEK, Course

TIMETABLE_START_HOUR = 8
TIMETABLE_END_HOUR = 20
_TOTAL_MINUTES = (TIMETABLE_END_HOUR - TIMETABLE_START_HOUR) * 60

# Python weekday(): Monday=0 ... Saturday=5, Sunday=6
_DAY_TO_PYTHON_WEEKDAY: dict[str, int] = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "saturday": 5,
    "sunday": 6,
}


def build_weekly_timetable(courses: list[Course]) -> dict[str, Any]:
    """Build normalized grid coordinates and summary stats for Saturday–Thursday 08:00–20:00."""
    days_map: dict[str, list[dict[str, Any]]] = {day: [] for day in DAYS_OF_WEEK}

    sorted_courses = sorted(courses, key=lambda c: (c.start_time, c.code))
    for idx, course in enumerate(sorted_courses):
        if course.day_of_week not in days_map:
            continue
        start_mins = (course.start_time.hour - TIMETABLE_START_HOUR) * 60 + course.start_time.minute
        end_mins = (course.end_time.hour - TIMETABLE_START_HOUR) * 60 + course.end_time.minute
        clamped_start = max(0, min(_TOTAL_MINUTES, start_mins))
        clamped_end = max(clamped_start + 30, min(_TOTAL_MINUTES, end_mins))

        top_pct = round((clamped_start / _TOTAL_MINUTES) * 100, 2)
        height_pct = round(((clamped_end - clamped_start) / _TOTAL_MINUTES) * 100, 2)

        days_map[course.day_of_week].append(
            {
                "course": course,
                "top_pct": top_pct,
                "height_pct": height_pct,
                "color_idx": idx % 6,
            }
        )

    total_credits = sum(c.credits for c in courses)
    total_hours = round(sum(c.duration_hours for c in courses), 1)

    return {
        "days": DAYS_OF_WEEK,
        "schedule_by_day": days_map,
        "hours_axis": list(range(TIMETABLE_START_HOUR, TIMETABLE_END_HOUR + 1)),
        "total_credits": total_credits,
        "total_hours": total_hours,
        "total_courses": len(courses),
    }


def _next_weekday_date(day_name: str, reference: date) -> date:
    target_wd = _DAY_TO_PYTHON_WEEKDAY.get(day_name, 5)
    delta = (target_wd - reference.weekday()) % 7
    return reference + timedelta(days=delta)


def _ics_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def generate_ics(courses: list[Course], lang: str = "fa", reference_date: date | None = None) -> str:
    """Generate a standards-compliant RFC 5545 iCalendar (.ics) file for weekly classes."""
    ref = reference_date or datetime.now(UTC).date()
    dtstamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Guilan University//Guilan Course Portal v2.0//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Guilan Course Schedule",
    ]

    for course in sorted(courses, key=lambda c: (DAYS_OF_WEEK.index(c.day_of_week) if c.day_of_week in DAYS_OF_WEEK else 0, c.start_time)):
        first_day = _next_weekday_date(course.day_of_week, ref)
        dtstart = datetime.combine(first_day, course.start_time).strftime("%Y%m%dT%H%M%S")
        dtend = datetime.combine(first_day, course.end_time).strftime("%Y%m%dT%H%M%S")
        instructor_name = course.instructor.full_name if course.instructor else ""
        summary = f"[{course.code}] {course.localized_title(lang)}"
        description = f"Credits: {course.credits}"
        if instructor_name:
            description += f" | Instructor: {instructor_name}"

        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:guilan-course-{course.id}-{course.code}@guilan.ac.ir",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART:{dtstart}",
                f"DTEND:{dtend}",
                "RRULE:FREQ=WEEKLY;COUNT=16",
                f"SUMMARY:{_ics_escape(summary)}",
                f"DESCRIPTION:{_ics_escape(description)}",
                "LOCATION:University of Guilan",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
