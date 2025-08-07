#courseapplication/models.py
from courseapplication import db,login_manager
from werkzeug.security import check_password_hash, generate_password_hash
from flask_login import UserMixin
from datetime import datetime 

@login_manager.user_loader
def load_user(user_id):
    """load user by ID for flask-login"""
    return User.query.get(int(user_id))


class User(db.Model,UserMixin):
    __tablename__ = 'users' 

    id = db.Column(db.Integer,primary_key=True)
    email = db.Column(db.String(120),unique = True,nullable=False, index= True)
    username = db.Column(db.String(64),unique = True, index= True,nullable=False)
    password_hash = db.Column(db.String(128),nullable= False)
    role = db.Column(db.String(20),nullable = False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    #relationships
    registrations = db.relationship('Registration', backref = 'student', lazy = 'dynamic')

    
    def __init__(self,email,username,password,role='student'):
        self.email = email 
        self.username = username 
        self.password_hash = generate_password_hash(password)
        self.role = role


    def check_password(self,password):
        #check if provided password mathces the hashed password
        return check_password_hash(self.password_hash,password)
    
    def is_admin(self):
        #check if user has admin role
        return self.role == 'admin'

    def is_student(self):
        #check if user has student role 
        return self.role == 'student'

    def __repr__(self):
        return f"<User {self.username}, role={self.role}>"
        
# ----------- Course Model -----------
class Course(db.Model):
    __tablename__ = 'courses'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(10), unique=True, nullable=False)
    instructor = db.Column(db.String(30), nullable=False)
    day = db.Column(db.String(20), nullable=False)  # e.g., 'Saturday'
    time = db.Column(db.String(20), nullable=False)  # e.g., '10:00-12:00'
    capacity = db.Column(db.Integer)
    prerequisite_title = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    #Relationships
    registrations = db.relationship('Registration', backref='course', lazy='dynamic')

    def __init__(self, title, code, instructor, day, time,capacity,prerequisite_title):
        self.title = title
        self.code = code
        self.instructor = instructor
        self.day = day
        self.time = time
        self.capacity = capacity
        self.prerequisite_title = prerequisite_title

    def get_registered_students_count(self):
        """Get the number of students registered for this course"""
        return self.registrations.count()
    
    def is_full(self):
        """Check if course has reached its capacity"""
        return self.get_registered_students_count() >= self.capacity

    def __repr__(self):
        return f"<Course {self.code}: {self.title}>" 

# ----------- Registration Model -----------
class Registration(db.Model):
    __tablename__ = 'registrations'

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'))
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('student_id', 'course_id', name='unique_student_course'),)

    def __init__(self, student_id, course_id):
        self.student_id = student_id
        self.course_id = course_id

    def __repr__(self):
        return f"<Registration student_id={self.student_id} course_id={self.course_id}>"
    

class CourseContent(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content_type = db.Column(db.String(20))  # مثلا 'text', 'video', 'pdf'
    content_body = db.Column(db.Text)  # برای متن یا لینک ویدیو
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)

    course = db.relationship('Course', backref='contents', lazy=True)


