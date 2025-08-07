#coruseapplication/forms.py
from flask_wtf import FlaskForm 
from wtforms import StringField,BooleanField,SubmitField,PasswordField,SelectField,ValidationError,IntegerField,TextAreaField
from wtforms.validators import DataRequired,Email,EqualTo,Length,NumberRange,Optional

from flask_login import current_user
from courseapplication.models import User ,Course


class RegisterationForm(FlaskForm):
    #form for user registeration
    email = StringField('Email:',validators=[DataRequired(),Email()])
    username = StringField('Username:',validators=[DataRequired(),Length(3,32,message="between 3 and 32 chars")])
    password = PasswordField('Password:',validators=[DataRequired(),EqualTo('pass_confirm',message = 'passwords must match')])
    pass_confirm = PasswordField('Password confirm:',validators=[DataRequired()])
    role = SelectField(default='student' ,choices=[('student','student'), ('admin','admin')], validators=[DataRequired()])
    submit = SubmitField('submit')


    def validate_email(self,field):
        #check if email already exists
        if User.query.filter_by(email=field.data).first():
            raise ValidationError("this email has been registered already")
    
    def validate_username(self,field):
        #check if username already exists
        if User.query.filter_by(username=field.data).first():
            raise ValidationError('this username has been registered already')
        
class LoginForm(FlaskForm):
    email = StringField('Email:',validators=[DataRequired(),Email()])
    password = PasswordField('Password:', validators=[DataRequired()])
    remember = BooleanField('remember me')
    submit = SubmitField('Login')



from wtforms.validators import Optional

class UpdateUserForm(FlaskForm):
    email = StringField('Email:', validators=[DataRequired(), Email()])
    username = StringField('Username:', validators=[DataRequired()])
    password = PasswordField('Password (leave blank to keep current)', validators=[Optional()])
    submit = SubmitField('Submit')

    def validate_email(self, field):
        existing_user = User.query.filter_by(email=field.data).first()
        if existing_user and existing_user.id != current_user.id:
            raise ValidationError("This email has been registered already")

    def validate_username(self, field):
        existing_user = User.query.filter_by(username=field.data).first()
        if existing_user and existing_user.id != current_user.id:
            raise ValidationError("This username has been used already")



class CourseForm(FlaskForm):
    #Form for course creation and editing
    title = StringField('title:',validators=[DataRequired(),Length(max=100,message="maximum 100 chars")])
    code = StringField('course code:',validators=[DataRequired(),Length(max=10,message="maximum is 10 chars") ])
    instructor = StringField('teacher:',validators=[DataRequired(),Length(max=100)])
    day = SelectField('date:', choices=[('Saturday', 'شنبه'), ('Sunday', 'یکشنبه'),('Monday', 'دوشنبه'),('Tuesday', 'سه‌شنبه'),('Wednesday', 'چهارشنبه'),('Thursday', 'پنج‌شنبه')])
    time = StringField('time:',validators=[DataRequired(),Length(max=20)])
    capacity = IntegerField('Capacity', validators=[DataRequired(),NumberRange(min=1,message="capacity must be a positive number")])
    prerequisite_title = StringField('Prerequisite Course Title', validators=[Optional(), Length(max=100)])
    submit = SubmitField('save courses')


class CourseContentForm(FlaskForm):
    title = StringField('Title:', validators=[DataRequired()])
    content_type = SelectField('Content type:', choices=[('text', 'متن'), ('video', 'ویدیو'), ('pdf', 'PDF')])
    content_body = TextAreaField('Text or content link:', validators=[DataRequired()])
    submit = SubmitField('Add content')
