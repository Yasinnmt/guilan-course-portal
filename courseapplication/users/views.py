#users/views.py
from flask import render_template,redirect,flash,request,url_for,Blueprint
from flask_login import login_required,login_user,logout_user,current_user
from courseapplication import db 
from courseapplication.models import User,Course,Registration
from courseapplication.forms import RegisterationForm, LoginForm,UpdateUserForm
from werkzeug.security import generate_password_hash

users = Blueprint('users',__name__)

@users.route('/register',methods=['GET','POST'])
def register():

    #Redirect authenticated users to home page 
    if current_user.is_authenticated:
        return redirect(url_for('core.index'))
    

    form = RegisterationForm()
    if form.validate_on_submit():
        user = User(email=form.email.data, username = form.username.data, password=form.password.data, role=form.role.data)
        db.session.add(user)
        db.session.commit()
        flash('registeration was succesful! you can now login','success')
        return redirect(url_for('users.login'))

        # Show form errors if validation fails
    if form.errors:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"{field.capitalize()}: {error}", 'danger')
    return render_template('register.html',form=form)

@users.route('/login',methods=['GET','POST'])
def login():

    #Redirect authenticated users to home page
    if current_user.is_authenticated:
        return redirect(url_for('core.index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and user.check_password(form.password.data):
            login_user(user,remember=form.remember.data)
            flash(f'welcome back, {user.username}!','success')
            next_page = request.args.get('next')
            if not next_page or not next_page.startswith('/'):
                next_page = url_for('core.index')
            return redirect(next_page)
        else:
            flash('Invalid email or password','danger')

    if form.errors:
        for field, errors in form.errors.items():
            for error in errors:
                flash(f"{field.capitalize()}: {error}", 'danger')
    return render_template('login.html',form = form)

@users.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out successfully', 'info')
    return redirect(url_for('core.index'))



@users.route('/account',methods=['POST','GET'])
@login_required
def account():
    form = UpdateUserForm(obj=current_user)
    if form.validate_on_submit():
        current_user.email = form.email.data
        current_user.username = form.username.data
        if form.password.data : 
            current_user.password_hash = generate_password_hash(form.password.data)
        db.session.commit()
        flash("Account has been updated",'success')
        return redirect(url_for('core.index'))
    return render_template('account.html',form=form)
