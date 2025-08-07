#core/views.py

from flask import render_template,redirect,url_for,flash,request,Blueprint

core = Blueprint('core',__name__)

@core.route('/')
def index():
    #home page route 
    return render_template('index.html')

@core.route('/about')
def about():
    #about page route
    return render_template('about.html')

    
