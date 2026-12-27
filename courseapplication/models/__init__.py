"""SQLAlchemy 2.0 domain models package."""

from courseapplication.models.audit import AuditLog
from courseapplication.models.content import (
    CONTENT_FILE,
    CONTENT_TEXT,
    CONTENT_VIDEO,
    VALID_CONTENT_TYPES,
    CourseContent,
)
from courseapplication.models.course import DAYS_OF_WEEK, Course
from courseapplication.models.enrollment import (
    PAYMENT_PAID,
    PAYMENT_SIMULATED,
    STATUS_DROPPED,
    STATUS_ENROLLED,
    STATUS_PASSED,
    STATUS_WAITLISTED,
    VALID_STATUSES,
    Enrollment,
)
from courseapplication.models.notification import Notification
from courseapplication.models.term import AcademicTerm
from courseapplication.models.user import (
    ROLE_ADMIN,
    ROLE_INSTRUCTOR,
    ROLE_STUDENT,
    VALID_ROLES,
    User,
)

__all__ = [
    "CONTENT_FILE",
    "CONTENT_TEXT",
    "CONTENT_VIDEO",
    "DAYS_OF_WEEK",
    "PAYMENT_PAID",
    "PAYMENT_SIMULATED",
    "ROLE_ADMIN",
    "ROLE_INSTRUCTOR",
    "ROLE_STUDENT",
    "STATUS_DROPPED",
    "STATUS_ENROLLED",
    "STATUS_PASSED",
    "STATUS_WAITLISTED",
    "VALID_CONTENT_TYPES",
    "VALID_ROLES",
    "VALID_STATUSES",
    "AcademicTerm",
    "AuditLog",
    "Course",
    "CourseContent",
    "Enrollment",
    "Notification",
    "User",
]
