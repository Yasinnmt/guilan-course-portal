#courseapplication/__init__.py
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate 
from flask_login import LoginManager,current_user
import os 

app = Flask(__name__)
app.config['SECRET_KEY'] = 'my_secret_key'



##################################################
############ data base configuration #############
##################################################
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir,'data.sqlite')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
Migrate(app,db)


##################################################
################### login confings ###############
##################################################
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'users.login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info' 




from courseapplication.core.views import core 
from courseapplication.users.views import users
from courseapplication.courses.views import courses
from courseapplication.students.views import student 


app.register_blueprint(users)
app.register_blueprint(core)
app.register_blueprint(courses)
app.register_blueprint(student)