from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from flask_login import login_required, current_user
from courseapplication.models import Course, Registration,CourseContent
from courseapplication import db
from datetime import datetime

student = Blueprint('student', __name__)

def parse_time_range(time_range):
    """Convert '10:00-12:00' to (datetime.time(10, 0), datetime.time(12, 0))"""
    start_str, end_str = time_range.split('-')
    start_time = datetime.strptime(start_str.strip(), '%H:%M').time()
    end_time = datetime.strptime(end_str.strip(), '%H:%M').time()
    return start_time, end_time

@student.route('/student/courses')
@login_required
def view_courses():
    if not current_user.is_student():
        flash("Access allowed only for students.", 'danger')
        return redirect(url_for('core.index'))

    courses = Course.query.all()
    return render_template('view_courses.html', courses=courses)

@student.route('/student/register/<int:course_id>', methods=['POST'])
@login_required
def register_course(course_id):
    if not current_user.is_student():
        flash("Only students can register.", 'danger')
        return redirect(url_for('core.index'))

    course = Course.query.get_or_404(course_id)

    # Already registered check
    existing = Registration.query.filter_by(student_id=current_user.id, course_id=course.id).first()
    if existing:
        flash("You have already registered for this course.", 'warning')
        return redirect(url_for('student.view_courses'))

    # Capacity check
    if course.is_full():
        flash("This course is full.", 'danger')
        return redirect(url_for('student.view_courses'))

    # Prerequisite check
    has_prerequisite = False  # Initialize to avoid errors
    if course.prerequisite_title:
        student_regs = Registration.query.filter_by(student_id=current_user.id).all()
    
        taken_titles = []
        for reg in student_regs:
            course_taken = Course.query.get(reg.course_id)
            if course_taken:
                taken_titles.append(course_taken.title)
    
        for title in taken_titles:
            if title == course.prerequisite_title:
                has_prerequisite = True
                break
    
        if not has_prerequisite:
            flash(f"You must complete prerequisite course '{course.prerequisite_title}' to register for '{course.title}'.", 'danger')
            return redirect(url_for('student.view_courses'))

    session['pending_course_id'] = course.id
    return redirect(url_for('student.fake_payment'))

@student.route('/student/payment', methods=['GET', 'POST'])
@login_required
def fake_payment():
    course_id = session.get('pending_course_id')
    if not course_id:
        flash("No course selected for registration.", "danger")
        return redirect(url_for('student.view_courses'))

    course = Course.query.get_or_404(course_id)

    if request.method == 'POST':
        result = request.form.get('result')
        if result == 'success':
            # Time conflict check
            student_regs = Registration.query.filter_by(student_id=current_user.id).all()
            new_day = course.day
            new_start, new_end = parse_time_range(course.time)

            for reg in student_regs:
                other = Course.query.get(reg.course_id)
                if other and other.day == new_day:
                    old_start, old_end = parse_time_range(other.time)
                    if new_start < old_end and new_end > old_start:
                        flash(f"Time conflict with course '{other.title}'.", 'danger')
                        return redirect(url_for('student.view_courses'))

            # Register
            registration = Registration(student_id=current_user.id, course_id=course.id)
            db.session.add(registration)
            db.session.commit()
            flash("Payment successful. Course registered.", 'success')
            session.pop('pending_course_id', None)
            return redirect(url_for('student.my_schedule'))
        else:
            flash("Payment failed. Registration canceled.", 'danger')
            session.pop('pending_course_id', None)
            return redirect(url_for('student.view_courses'))

    return render_template('fake_payment.html', course=course)

@student.route('/student/schedule')
@login_required
def my_schedule():
    if not current_user.is_student():
        flash("Access allowed only for students.", 'danger')
        return redirect(url_for('core.index'))

    registrations = Registration.query.filter_by(student_id=current_user.id).all()
    courses = []
    for reg in registrations:
        course = Course.query.get(reg.course_id)
        if course:
            courses.append(course)
    return render_template('my_schedule.html', courses=courses)

@student.route('/student/drop_course/<int:course_id>', methods=['POST'])
@login_required
def drop_course(course_id):
    if not current_user.is_student():
        flash("Only students can drop courses.", "danger")
        return redirect(url_for('core.index'))

    registration = Registration.query.filter_by(student_id=current_user.id, course_id=course_id).first()
    if registration:
        db.session.delete(registration)
        db.session.commit()
        flash("Course dropped successfully.", "success")
    else:
        flash("You are not registered in this course.", "warning")

    return redirect(url_for('student.my_schedule'))



@student.route('/student/course_contents/<int:course_id>')
@login_required
def student_course_contents(course_id):
    if not current_user.is_student():
        flash("Access allowed only for students.", "danger")
        return redirect(url_for('core.index'))

    # بررسی ثبت‌نام دانشجو در دوره
    registration = Registration.query.filter_by(student_id=current_user.id, course_id=course_id).first()
    if not registration:
        flash("You are not registered for this course.", "danger")
        return redirect(url_for('student.my_schedule'))

    # گرفتن دوره و محتواها
    course = Course.query.get_or_404(course_id)
    contents = course.contents  # فرض می‌کنیم رابطه‌ی backref تعریف شده در مدل course->contents هست
    return render_template('student/course_contents.html', course=course, contents=contents)


@student.route('/my_schedule/<int:course_id>/contents')
@login_required
def view_course_contents(course_id):
    course = Course.query.get_or_404(course_id)

    # فقط اگر دانشجو این دوره رو ثبت‌نام کرده باشه اجازه بده
    registration = Registration.query.filter_by(course_id=course_id, student_id=current_user.id).first()
    if not registration:
        flash("شما در این دوره ثبت‌نام نکرده‌اید.", "danger")
        return redirect(url_for('student.my_schedule'))

    contents = CourseContent.query.filter_by(course_id=course_id).all()
    return render_template('view_contents.html', course=course, contents=contents)
