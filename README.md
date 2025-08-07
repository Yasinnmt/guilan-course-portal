# 🏫 Flask Course Registration Portal

A smart web-based portal for managing and registering university courses with role-based access for admins (instructors) and students.

---

## 🚀 Features

- 🧑‍🏫 **Admin Panel**
  - Add, manage, edit, and delete courses
  - Set capacity, prerequisites, schedule (day & time)
  
- 🧑‍🎓 **Student Panel**
  - View available courses
  - Smart registration system:
    - Checks for prerequisites
    - Prevents schedule conflicts
    - Checks course capacity
  - Simulated payment process
  - View and manage personal schedule

- 🔐 **Authentication**
  - Secure login & signup
  - Role-based access control (Student / Admin)
  - Password hashing with Werkzeug

- 🎨 **Responsive UI**
  - Clean Bootstrap-based layout
  - Dark/light mode toggle
  - About page, testimonials, and more

---

## 🗂️ Project Structure


app.py
courseapplication/
│
├── core/         # Main pages (home, about)
├── users/        # User auth & role management
├── courses/      # Course management (admin)
├── students/     # Course registration (student)
├── templates/    # HTML templates
├── __init__.py   # App setup & configuration
├── models.py     # Database models
└── forms.py      # Forms for registration/login/account update etc.


---

## ⚙️ How to Run

1. Clone the repository

```bash
git clone https://github.com/your-username/your-repo.git
cd your-repo

---

python -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate
pip install -r requirements.txt

---

python app.py #final stage 



## Technologies Used

- Python
- Flask
- Flask-Login
- Flask-Migrate
- SQLAlchemy
- Bootstrap
- HTML/CSS/JS



## ✍️ Author

Developed by **Yasin Nemati**  
Computer Science Student @ University of Guilan




