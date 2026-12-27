"""Flask CLI commands for seeding realistic demo data and creating admins."""

from __future__ import annotations

from datetime import time

import click
from flask import Flask
from sqlalchemy import select

from courseapplication.extensions import db
from courseapplication.models import (
    CONTENT_TEXT,
    CONTENT_VIDEO,
    PAYMENT_PAID,
    ROLE_ADMIN,
    ROLE_INSTRUCTOR,
    ROLE_STUDENT,
    STATUS_ENROLLED,
    STATUS_PASSED,
    AcademicTerm,
    AuditLog,
    Course,
    CourseContent,
    Enrollment,
    Notification,
    User,
)


def register_cli(app: Flask) -> None:
    """Attach management CLI commands to the Flask application."""

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True, help="Admin email address.")
    @click.option("--username", prompt=True, help="Admin username.")
    @click.option("--full-name", prompt=True, default="System Administrator")
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin_cmd(email: str, username: str, full_name: str, password: str) -> None:
        """Create an administrator account safely from the command line."""
        existing = db.session.execute(
            select(User).where((User.email == email.lower()) | (User.username == username))
        ).scalar_one_or_none()
        if existing:
            click.secho("Error: A user with that email or username already exists.", fg="red")
            return

        admin = User(
            full_name=full_name.strip(),
            username=username.strip(),
            email=email.strip().lower(),
            role=ROLE_ADMIN,
        )
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        click.secho(f"Admin account '{admin.username}' created successfully.", fg="green")

    @app.cli.command("seed")
    @click.option("--reset", is_flag=True, help="Drop and recreate all tables before seeding.")
    def seed_cmd(reset: bool) -> None:
        """Populate the database with realistic University of Guilan Computer Science demo data."""
        if reset:
            db.drop_all()
        db.create_all()

        existing_admin = db.session.execute(
            select(User).where(User.email == "admin@guilan.ac.ir")
        ).scalar_one_or_none()
        if existing_admin:
            click.secho("Database is already seeded. Use `flask seed --reset` to reseed.", fg="yellow")
            return

        # 1. Users
        admin = User(
            full_name="دکتر مدیر سیستم / System Admin",
            username="admin",
            email="admin@guilan.ac.ir",
            role=ROLE_ADMIN,
        )
        admin.set_password("Admin@1234")

        dr_rezai = User(
            full_name="دکتر مریم رضایی / Dr. Maryam Rezaei",
            username="dr_rezaei",
            email="rezaei@guilan.ac.ir",
            role=ROLE_INSTRUCTOR,
        )
        dr_rezai.set_password("Instructor@1234")

        dr_karimi = User(
            full_name="دکتر حسین کریمی / Dr. Hossein Karimi",
            username="dr_karimi",
            email="karimi@guilan.ac.ir",
            role=ROLE_INSTRUCTOR,
        )
        dr_karimi.set_password("Instructor@1234")

        student_yasin = User(
            full_name="یاسین نعمتی / Yasin Nemati",
            username="yasin",
            email="yasin@guilan.ac.ir",
            role=ROLE_STUDENT,
        )
        student_yasin.set_password("Student@1234")

        student_sara = User(
            full_name="سارا محمدی / Sara Mohammadi",
            username="sara",
            email="sara@guilan.ac.ir",
            role=ROLE_STUDENT,
        )
        student_sara.set_password("Student@1234")

        db.session.add_all([admin, dr_rezai, dr_karimi, student_yasin, student_sara])
        db.session.flush()

        # 1b. Academic Terms
        prev_term = AcademicTerm(
            code="1404-2",
            name_en="Spring 2026 (Archived)",
            name_fa="نیم‌سال دوم ۱۴۰۴-۱۴۰۵ (آرشیو)",
            is_active=False,
            registration_open=False,
        )
        active_term = AcademicTerm(
            code="1405-1",
            name_en="Fall 2026 (Current Term)",
            name_fa="نیم‌سال اول ۱۴۰۵-۱۴۰۶ (ترم جاری)",
            is_active=True,
            registration_open=True,
        )
        db.session.add_all([prev_term, active_term])
        db.session.flush()

        # 2. Courses (with real prerequisite chain)
        cs101 = Course(
            code="CS101",
            title_en="Fundamentals of Programming",
            title_fa="مبانی برنامه‌نویسی",
            description_en="Core problem solving, control flow, functions, and Python fundamentals.",
            description_fa="آشنایی با الگوریتم، ساختارهای کنترل، توابع و مبانی برنامه‌نویسی با پایتون.",
            credits=3,
            instructor_id=dr_rezai.id,
            term_id=active_term.id,
            day_of_week="saturday",
            start_time=time(8, 30),
            end_time=time(10, 30),
            capacity=35,
            tuition_fee=450000,
        )
        math101 = Course(
            code="MATH101",
            title_en="Discrete Mathematics",
            title_fa="ریاضیات گسسته",
            description_en="Logic, set theory, combinatorics, relations, and graph theory basics.",
            description_fa="منطق ریاضی، نظریه مجموعه‌ها، ترکیبیات، رابطه‌ها و مبانی نظریه گراف.",
            credits=3,
            instructor_id=dr_karimi.id,
            term_id=active_term.id,
            day_of_week="sunday",
            start_time=time(10, 0),
            end_time=time(12, 0),
            capacity=30,
            tuition_fee=400000,
        )
        db.session.add_all([cs101, math101])
        db.session.flush()

        cs201 = Course(
            code="CS201",
            title_en="Data Structures & Algorithms",
            title_fa="ساختمان داده‌ها و الگوریتم‌ها",
            description_en="Trees, heaps, hash tables, graphs, and asymptotic complexity analysis.",
            description_fa="درخت‌ها، هیپ، جداول درهم‌سازی، گراف‌ها و تحلیل پیچیدگی زمانی الگوریتم‌ها.",
            credits=3,
            instructor_id=dr_rezai.id,
            term_id=active_term.id,
            day_of_week="saturday",
            start_time=time(10, 30),
            end_time=time(12, 30),
            capacity=30,
            tuition_fee=550000,
            prerequisite_id=cs101.id,
        )
        cs204 = Course(
            code="CS204",
            title_en="Database Systems",
            title_fa="پایگاه داده‌ها",
            description_en="Relational algebra, ER modeling, normalization, SQL, indexing, and transactions.",
            description_fa="جبر رابطه‌ای، مدل‌سازی ER، نرمال‌سازی، SQL، ایندکس‌گذاری و تراکنش‌ها.",
            credits=3,
            instructor_id=dr_karimi.id,
            term_id=active_term.id,
            day_of_week="monday",
            start_time=time(13, 30),
            end_time=time(15, 30),
            capacity=25,
            tuition_fee=550000,
            prerequisite_id=cs101.id,
        )
        cs210 = Course(
            code="CS210",
            title_en="Web Engineering with Python",
            title_fa="مهندسی وب با پایتون",
            description_en="Layered Flask architecture, REST APIs, authentication, testing, and deployment.",
            description_fa="معماری لایه‌ای با Flask، طراحی REST API، امنیت، تست‌نویسی و استقرار.",
            credits=3,
            instructor_id=dr_rezai.id,
            term_id=active_term.id,
            day_of_week="tuesday",
            start_time=time(14, 0),
            end_time=time(16, 30),
            capacity=20,
            tuition_fee=600000,
            prerequisite_id=cs101.id,
        )
        cs301 = Course(
            code="CS301",
            title_en="Operating Systems",
            title_fa="سیستم‌های عامل",
            description_en="Processes, concurrency, deadlocks, memory management, and file systems.",
            description_fa="فرآیندها، همروندی، بن‌بست، مدیریت حافظه و سیستم‌های فایل.",
            credits=3,
            instructor_id=dr_karimi.id,
            term_id=active_term.id,
            day_of_week="wednesday",
            start_time=time(9, 0),
            end_time=time(11, 0),
            capacity=25,
            tuition_fee=600000,
            prerequisite_id=cs201.id,
        )
        cs315 = Course(
            code="CS315",
            title_en="Artificial Intelligence",
            title_fa="هوش مصنوعی",
            description_en="Heuristic search, constraint satisfaction, probabilistic reasoning, and ML intro.",
            description_fa="جستجوی اکتشافی، ارضای محدودیت، استدلال احتمالاتی و مقدمه‌ای بر یادگیری ماشین.",
            credits=3,
            instructor_id=dr_rezai.id,
            term_id=active_term.id,
            day_of_week="thursday",
            start_time=time(10, 0),
            end_time=time(12, 0),
            capacity=20,
            tuition_fee=650000,
            prerequisite_id=cs201.id,
        )
        db.session.add_all([cs201, cs204, cs210, cs301, cs315])
        db.session.flush()

        # 3. Sample Enrollments (Yasin already passed CS101 & MATH101, enrolled in CS201 & CS210)
        enrollments = [
            Enrollment(
                student_id=student_yasin.id,
                course_id=cs101.id,
                status=STATUS_PASSED,
                payment_status=PAYMENT_PAID,
                receipt_ref="GUP-SEED-0001",
            ),
            Enrollment(
                student_id=student_yasin.id,
                course_id=math101.id,
                status=STATUS_PASSED,
                payment_status=PAYMENT_PAID,
                receipt_ref="GUP-SEED-0002",
            ),
            Enrollment(
                student_id=student_yasin.id,
                course_id=cs201.id,
                status=STATUS_ENROLLED,
                payment_status=PAYMENT_PAID,
                receipt_ref="GUP-SEED-0003",
            ),
            Enrollment(
                student_id=student_yasin.id,
                course_id=cs210.id,
                status=STATUS_ENROLLED,
                payment_status=PAYMENT_PAID,
                receipt_ref="GUP-SEED-0004",
            ),
            Enrollment(
                student_id=student_sara.id,
                course_id=cs101.id,
                status=STATUS_ENROLLED,
                payment_status=PAYMENT_PAID,
                receipt_ref="GUP-SEED-0005",
            ),
        ]
        db.session.add_all(enrollments)

        # 4. Sample Course Contents
        contents = [
            CourseContent(
                course_id=cs201.id,
                title="Week 1: Asymptotic Complexity & Big-O Notation",
                content_type=CONTENT_TEXT,
                content_body=(
                    "Review Chapters 1–3 of CLRS before Saturday's session. "
                    "Focus on Big-O, Big-Omega, Big-Theta, and solving recurrences with the Master Theorem."
                ),
            ),
            CourseContent(
                course_id=cs201.id,
                title="Lecture Video: Binary Search Trees & Heaps",
                content_type=CONTENT_VIDEO,
                content_body="https://www.youtube.com/watch?v=mtHhkfsR8gE",
            ),
            CourseContent(
                course_id=cs210.id,
                title="Syllabus & Flask Layered Architecture Guide",
                content_type=CONTENT_TEXT,
                content_body=(
                    "Welcome to Web Engineering! All course projects must separate HTTP views from "
                    "domain services, validate inputs via WTForms, and ship automated pytest suites."
                ),
            ),
        ]
        db.session.add_all(contents)

        # 5. Initial Audit Event & Welcome Notification
        db.session.add(
            AuditLog(
                actor_id=admin.id,
                actor_username=admin.username,
                action="system.seeded",
                target_type="term",
                target_id=str(active_term.id),
                ip_address="127.0.0.1",
                details=f"Initialized term {active_term.code} with 7 courses and demo accounts",
            )
        )
        db.session.add(
            Notification(
                user_id=student_yasin.id,
                title_key="notifications.new_material_title",
                body_key="notifications.new_material_body",
                params_json='{"title": "Week 1: Asymptotic Complexity & Big-O Notation", "course": "CS201"}',
                link_url=f"/student/courses/{cs201.id}/contents",
            )
        )
        db.session.commit()

        click.secho("Database seeded successfully with University of Guilan demo data!", fg="green")
        click.echo("Demo credentials:")
        click.echo("  Admin:      admin@guilan.ac.ir      / Admin@1234")
        click.echo("  Instructor: rezaei@guilan.ac.ir     / Instructor@1234")
        click.echo("  Student:    yasin@guilan.ac.ir      / Student@1234 (passed CS101, enrolled CS201 & CS210)")
        click.echo("  Student:    sara@guilan.ac.ir       / Student@1234 (enrolled CS101)")
