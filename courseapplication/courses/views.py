from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from courseapplication import db 
from courseapplication.models import Course ,User, Registration,CourseContent
from courseapplication.forms import CourseForm,CourseContentForm

courses = Blueprint('courses', __name__)

@courses.route('/add_course', methods=['GET', 'POST'])
@login_required
def add_course():
    # Add new course route - only accessible by admin users

    if current_user.role != 'admin':
        flash('Only admins can add course.', 'danger')
        return redirect(url_for('core.index'))
    
    form = CourseForm()

    if form.validate_on_submit():
        course = Course(
            title=form.title.data,
            code=form.code.data,
            instructor=form.instructor.data,
            day=form.day.data,
            time=form.time.data,
            capacity=form.capacity.data,
            prerequisite_title=form.prerequisite_title.data
        )
        db.session.add(course)
        db.session.commit()
        flash('Course added successfully!', 'success')
        return redirect(url_for('courses.manage_courses'))
    
    return render_template('add_course.html', form=form)

@courses.route('/manage_courses')
@login_required
def manage_courses():
    if current_user.role != 'admin':
        flash('Only admins can access this page', 'danger')
        return redirect(url_for('core.index'))
    courses = Course.query.all()
    return render_template('manage_courses.html', courses=courses)

@courses.route('/edit_course/<int:course_id>', methods=['GET', 'POST'])
@login_required
def edit_course(course_id):
    if current_user.role != 'admin':
        flash('Only admins can edit courses.', 'danger')
        return redirect(url_for('core.index'))

    course = Course.query.get_or_404(course_id)
    form = CourseForm(obj=course)
    
    if form.validate_on_submit():
        existing_course = Course.query.filter_by(code=form.code.data).first()
        if existing_course and existing_course.id != course.id:
            flash('This course code is already used by another course.', 'danger')
            return render_template('edit_course.html', form=form, course=course)

        course.title = form.title.data
        course.code = form.code.data
        course.instructor = form.instructor.data
        course.day = form.day.data
        course.time = form.time.data
        course.capacity = form.capacity.data
        course.prerequisite_title = form.prerequisite_title.data

        db.session.commit()
        flash('Course updated successfully!', 'success')
        return redirect(url_for('courses.manage_courses'))
    
    return render_template('edit_course.html', form=form, course=course)

@courses.route('/delete_course/<int:course_id>', methods=['POST'])
@login_required
def delete_course(course_id):
    if current_user.role != 'admin':
        flash('Only admins can delete courses.', 'danger')
        return redirect(url_for('core.index'))

    course = Course.query.get_or_404(course_id)
    db.session.delete(course)
    db.session.commit()
    flash('Course deleted successfully!', 'success')
    return redirect(url_for('courses.manage_courses'))


@courses.route('/manage_users')
@login_required 
def manage_users():
    if current_user.role != 'admin':
        flash('Only admins can access this page', 'danger')
        return redirect(url_for('core.index'))
     
    users = User.query.all()
    user_courses = {}
    for user in users :
        registraition =  Registration.query.filter_by(student_id = user.id).all()
        course_list = []
        for reg in registraition:
            course = Course.query.get(reg.course_id)
            if course :
                course_list.append(course)
        user_courses[user] = course_list

    return render_template('manage_users.html',user_courses=user_courses)


@courses.route('/delete_user/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if current_user.role != 'admin':
        flash('Only admins can perform this action.', 'danger')
        return redirect(url_for('core.index'))

    user = User.query.get_or_404(user_id)

    if user.role == 'admin':
        flash('You cannot delete another admin.', 'danger')
        return redirect(url_for('courses.manage_users'))

    # Delete all their registrations first
    Registration.query.filter_by(student_id=user.id).delete()
    db.session.delete(user)
    db.session.commit()
    flash('User deleted successfully.', 'success')
    return redirect(url_for('courses.manage_users'))





@courses.route('/course/<int:course_id>/contents')
@login_required
def course_contents(course_id):
    course = Course.query.get_or_404(course_id)
    contents = CourseContent.query.filter_by(course_id=course.id).all()
    return render_template('course_contents.html', course=course, contents=contents)

@courses.route('/course/<int:course_id>/add_content', methods=['GET', 'POST'])
@login_required
def add_course_content(course_id):
    if current_user.role != 'admin':
        flash('فقط مدیران می‌توانند محتوا اضافه کنند.', 'danger')
        return redirect(url_for('core.index'))
    
    form = CourseContentForm()
    if form.validate_on_submit():
        content = CourseContent(
            title=form.title.data,
            content_type=form.content_type.data,
            content_body=form.content_body.data,
            course_id=course_id
        )
        db.session.add(content)
        db.session.commit()
        flash('Content add successfully', 'success')
        return redirect(url_for('courses.course_contents', course_id=course_id))

    return render_template('add_course_content.html', form=form,course=Course.query.get_or_404(course_id))





@courses.route('/course/<int:course_id>/contents/<int:content_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_course_content(course_id, content_id):
    course = Course.query.get_or_404(course_id)
    content = CourseContent.query.get_or_404(content_id)
    
    form = CourseContentForm(obj=content)

    if form.validate_on_submit():
        content.title = form.title.data
        content.content_type = form.content_type.data
        content.content_body = form.content_body.data
        db.session.commit()
        flash('Content updated successfully!', 'success')
        return redirect(url_for('courses.course_contents', course_id=course.id))
    
    return render_template('edit_course_content.html', form=form, course=course, content=content)
