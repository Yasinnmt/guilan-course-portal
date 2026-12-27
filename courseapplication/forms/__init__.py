"""WTForms package exports."""

from courseapplication.forms.admin_forms import (
    AcademicTermForm,
    AdminCreateUserForm,
    UpdateUserRoleForm,
)
from courseapplication.forms.auth_forms import LoginForm, RegisterForm, UpdateProfileForm
from courseapplication.forms.course_forms import CourseContentForm, CourseForm

__all__ = [
    "AcademicTermForm",
    "AdminCreateUserForm",
    "CourseContentForm",
    "CourseForm",
    "LoginForm",
    "RegisterForm",
    "UpdateProfileForm",
    "UpdateUserRoleForm",
]
