"""Admin user creation and role management forms."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length

from courseapplication.models import VALID_ROLES


class UpdateUserRoleForm(FlaskForm):
    """Form for updating a user's RBAC role."""

    role = SelectField(
        "Role",
        choices=[(role, role) for role in VALID_ROLES],
        validators=[DataRequired()],
    )
    submit = SubmitField("Update")


class AdminCreateUserForm(FlaskForm):
    """Form allowing administrators to provision student, instructor, or admin accounts."""

    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=64)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8, max=128)])
    role = SelectField(
        "Role",
        choices=[(role, role) for role in VALID_ROLES],
        validators=[DataRequired()],
    )
    submit = SubmitField("Create User")


class AcademicTermForm(FlaskForm):
    """Form for creating a new academic semester/term."""

    code = StringField("Code", validators=[DataRequired(), Length(min=3, max=24)])
    name_fa = StringField("Persian Name", validators=[DataRequired(), Length(min=2, max=120)])
    name_en = StringField("English Name", validators=[DataRequired(), Length(min=2, max=120)])
    is_active = BooleanField("Set Active")
    registration_open = BooleanField("Registration Open", default=True)
    submit = SubmitField("Create Term")
