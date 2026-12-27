"""Course management and course content WTForms."""

from __future__ import annotations

from flask_wtf import FlaskForm
from flask_wtf.file import FileField
from wtforms import IntegerField, SelectField, StringField, SubmitField, TextAreaField, TimeField
from wtforms.validators import DataRequired, Length, NumberRange, Optional

from courseapplication.models import CONTENT_FILE, CONTENT_TEXT, CONTENT_VIDEO, DAYS_OF_WEEK


class CourseForm(FlaskForm):
    """Form for creating and editing bilingual courses."""

    code = StringField("Code", validators=[DataRequired(), Length(min=2, max=16)])
    title_en = StringField("English Title", validators=[DataRequired(), Length(max=120)])
    title_fa = StringField("Persian Title", validators=[DataRequired(), Length(max=120)])
    description_en = TextAreaField("English Description", validators=[Optional(), Length(max=2000)])
    description_fa = TextAreaField("Persian Description", validators=[Optional(), Length(max=2000)])
    credits = IntegerField("Credits", validators=[DataRequired(), NumberRange(min=1, max=4)])
    instructor_id = SelectField("Instructor", coerce=int, validators=[Optional()])
    day_of_week = SelectField(
        "Day of Week",
        choices=[(day, day) for day in DAYS_OF_WEEK],
        validators=[DataRequired()],
    )
    start_time = TimeField("Start Time", format="%H:%M", validators=[DataRequired()])
    end_time = TimeField("End Time", format="%H:%M", validators=[DataRequired()])
    capacity = IntegerField("Capacity", validators=[DataRequired(), NumberRange(min=1, max=500)])
    tuition_fee = IntegerField(
        "Tuition Fee",
        default=0,
        validators=[NumberRange(min=0, max=100_000_000)],
    )
    prerequisite_id = SelectField("Prerequisite", coerce=int, validators=[Optional()])
    submit = SubmitField("Save Course")


class CourseContentForm(FlaskForm):
    """Form for adding or editing text notes, video links, and uploaded files."""

    title = StringField("Title", validators=[DataRequired(), Length(max=200)])
    content_type = SelectField(
        "Content Type",
        choices=[
            (CONTENT_TEXT, CONTENT_TEXT),
            (CONTENT_VIDEO, CONTENT_VIDEO),
            (CONTENT_FILE, CONTENT_FILE),
        ],
        validators=[DataRequired()],
    )
    content_body = TextAreaField("Body / URL", validators=[Optional(), Length(max=10000)])
    file = FileField("File", validators=[Optional()])
    submit = SubmitField("Save Material")
