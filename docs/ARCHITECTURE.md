# Technical Design Document — Guilan Course Portal (v2.0)

## 1. Architecture Overview
The system implements the **Flask Application Factory** pattern with a strict **Layered Architecture** where both Server-Side Rendered (SSR) HTML Blueprints and the JSON REST API Blueprint consume the **exact same Service Layer**:

```mermaid
flowchart TD
    Browser["Web Browser (SSR HTML)"] --> SSR["SSR Blueprints (core, auth, admin, instructor, student)"]
    Client["API Client / Health Check"] --> API["REST API Blueprint (/api/v1)"]
    SSR --> Forms["WTForms + Global CSRFProtect"]
    SSR --> Decorators["@login_required + @role_required"]
    API --> Decorators
    SSR --> Services["Service Layer (Auth, Course, Enrollment, Content, Schedule, Analytics)"]
    API --> Services
    Services --> Models["SQLAlchemy 2.0 Models"]
    Models --> DB[("SQLite (Dev/Test) / PostgreSQL (Prod)")]
    Services --> Storage["instance/uploads/ (Private Files)"]
```

### Core Architectural Decisions
1. **Zero Business Logic in Views**: Blueprints handle HTTP parsing, calling services, mapping domain exceptions (`DomainError`) to translated flash messages or JSON errors, and returning responses.
2. **Unbound Extensions**: `db`, `migrate`, `login_manager`, and `csrf` live in `courseapplication/extensions.py` and bind inside `create_app(config_name)`.
3. **Python 3.13 & SQLAlchemy 2.0 Native**: Uses `db.session.execute(db.select(...))`, `db.session.get()`, and timezone-aware `datetime.now(timezone.utc)` everywhere (zero `Model.query.get()` or `datetime.utcnow()`).
4. **Database Portability**: Runs out of the box with SQLite locally and switches seamlessly to PostgreSQL via `DATABASE_URL` in Docker/production.

---

## 2. Target Directory Structure

```text
guilan-course-portal/
├── app.py                        # WSGI entry point (`app = create_app()`)
├── config.py                     # DevelopmentConfig, TestingConfig, ProductionConfig
├── requirements.txt              # Clean, Python 3.13-compatible pinned dependencies
├── pyproject.toml                # Ruff & Pytest configuration
├── Dockerfile                    # Multi-stage / slim Python 3.13 production image (Gunicorn)
├── docker-compose.yml            # One-command container startup
├── .github/
│   └── workflows/
│       └── ci.yml                # Automated ruff lint + pytest coverage CI pipeline
├── .env.example                  # Documented environment variable template
├── .gitignore                    # Excludes .env, instance/, *.sqlite, __pycache__, .coverage
├── prd.md
├── design.md
├── gemini.md
├── tasks.md
├── README.md                     # Portfolio-grade documentation
├── migrations/                   # Clean Alembic migrations for v2.0 schema
├── courseapplication/
│   ├── __init__.py               # create_app(), security headers, logging, error handlers, CLI
│   ├── extensions.py             # db, migrate, login_manager, csrf
│   ├── decorators.py             # @role_required(*roles)
│   ├── exceptions.py             # DomainError, EnrollmentError, ValidationError, AuthorizationError
│   ├── cli.py                    # `flask seed` & `flask create-admin`
│   ├── i18n/
│   │   ├── __init__.py           # Locale helpers, t(key, **kwargs), day/role formatters
│   │   ├── en.json               # Complete English translation catalog
│   │   └── fa.json               # Complete Persian translation catalog
│   ├── models/
│   │   ├── __init__.py           # Exports User, Course, Enrollment, CourseContent
│   │   ├── user.py               # User model + Role constants
│   │   ├── course.py             # Course model (bilingual titles/descriptions, Day/Time, prereq FK)
│   │   ├── enrollment.py         # Enrollment model (status, payment_status, receipt_ref)
│   │   └── content.py            # CourseContent model (text/video/file metadata)
│   ├── services/
│   │   ├── __init__.py
│   │   ├── auth_service.py       # Registration (student-only), login check, profile update, safe redirects
│   │   ├── course_service.py     # Course CRUD, search/filter/pagination, prereq cycle detection
│   │   ├── enrollment_service.py # Validate rules, atomic enroll/reactivate, safe drop, roster grading
│   │   ├── content_service.py    # Content CRUD, URL sanitization, magic-byte file upload & auth download
│   │   ├── schedule_service.py   # Weekly timetable grid builder, exact hours calc, RFC 5545 .ics generator
│   │   └── analytics_service.py  # Admin dashboard KPIs, fill rates, top courses
│   ├── forms/
│   │   ├── __init__.py
│   │   ├── auth_forms.py         # RegisterForm, LoginForm, UpdateProfileForm
│   │   ├── course_forms.py       # CourseForm, CourseContentForm
│   │   └── admin_forms.py        # UpdateUserRoleForm
│   ├── blueprints/
│   │   ├── core/                 # /, /about, /set-lang/<lang>
│   │   ├── auth/                 # /register, /login, /logout, /account
│   │   ├── admin/                # /admin/dashboard, /admin/courses/*, /admin/users/*
│   │   ├── instructor/           # /instructor/dashboard, /instructor/courses/<id>/roster|contents
│   │   ├── student/              # /student/courses, /register, /payment, /schedule, /schedule.ics, /drop, /contents
│   │   └── api/                  # /api/v1/health, /api/v1/courses, /api/v1/courses/<id>, /api/v1/me/schedule
│   ├── static/
│   │   ├── css/
│   │   │   ├── design-system.css # Design tokens, typography, layout, cards, tables, RTL/LTR logical CSS
│   │   │   └── timetable.css     # Responsive weekly timetable grid styles
│   │   └── js/
│   │       └── main.js           # Lightweight interactive helpers (confirmations, filter UX)
│   └── templates/
│       ├── base.html             # Lightweight RTL/LTR base layout, unified navbar & flash messages
│       ├── macros/
│       │   └── ui.html           # Reusable Jinja macros (pagination, badges, empty states)
│       ├── errors/               # 403.html, 404.html, 500.html
│       ├── core/                 # index.html, about.html
│       ├── auth/                 # login.html, register.html, account.html
│       ├── admin/                # dashboard.html, manage_courses.html, course_form.html, manage_users.html
│       ├── instructor/           # dashboard.html, course_roster.html, contents.html, content_form.html
│       └── student/              # view_courses.html, payment.html, schedule.html, contents.html
└── tests/
    ├── conftest.py               # App, client, db, and seeded role/course fixtures
    ├── test_auth.py              # Signup role lock, login, open redirect, profile/password update
    ├── test_rbac.py              # Access control matrix for Guest, Student, Instructor, Admin
    ├── test_courses.py           # Course CRUD, duplicate code, prerequisite cycle detection, search/pagination
    ├── test_enrollment.py        # Capacity, duplicate, prereq, overlap, 20-credit cap, drop/re-enroll, passed-drop block
    ├── test_content.py           # URL sanitization, magic-byte check, private download auth, file cleanup
    ├── test_schedule.py          # Exact hours calculation, timetable grid structure, .ics export validity
    ├── test_api.py               # /api/v1/health, /courses, /courses/<id>, /me/schedule
    └── test_i18n.py              # FA/EN toggle, RTL/LTR HTML, key parity between en.json and fa.json
```

---

## 3. Database Schema (SQLAlchemy 2.0)

```mermaid
erDiagram
    USERS ||--o{ COURSES : "teaches (instructor_id)"
    USERS ||--o{ ENROLLMENTS : "enrolls (student_id)"
    COURSES ||--o{ ENROLLMENTS : "has"
    COURSES ||--o{ COURSE_CONTENTS : "contains"
    COURSES |o--o{ COURSES : "prerequisite_id"

    USERS {
        int id PK
        string full_name
        string username UK
        string email UK
        string password_hash "String(256)"
        string role "student | instructor | admin"
        datetime created_at "UTC"
    }

    COURSES {
        int id PK
        string code UK
        string title_en
        string title_fa
        text description_en
        text description_fa
        int credits "1..4"
        int instructor_id FK "nullable, SET NULL"
        string day_of_week "saturday..thursday"
        time start_time
        time end_time
        int capacity ">= 1"
        int tuition_fee ">= 0"
        int prerequisite_id FK "nullable, SET NULL"
        datetime created_at "UTC"
    }

    ENROLLMENTS {
        int id PK
        int student_id FK "CASCADE"
        int course_id FK "CASCADE"
        string status "enrolled | passed | dropped"
        string payment_status "paid | simulated"
        string receipt_ref "nullable"
        datetime registered_at "UTC"
    }

    COURSE_CONTENTS {
        int id PK
        int course_id FK "CASCADE"
        string title
        string content_type "text | video | file"
        text content_body "text or validated URL"
        string file_path "UUID filename in instance/uploads"
        string original_filename "nullable"
        datetime created_at "UTC"
    }
```

### Referential Integrity & Constraints
- `Enrollment`: `UniqueConstraint('student_id', 'course_id', name='uq_student_course')`.
- `Course.enrollments` and `Course.contents`: `cascade="all, delete-orphan"`.
- `User.enrollments`: `cascade="all, delete-orphan"`.
- `Course.instructor_id`: `nullable=True`, `ForeignKey('users.id', ondelete='SET NULL')` so removing/demoting an instructor never causes FK crashes.
- `Course.prerequisite_id`: `nullable=True`, `ForeignKey('courses.id', ondelete='SET NULL')`.
- `Course.localized_title(lang)` and `Course.localized_description(lang)` return the matching language field with automatic fallback to the other language if empty.

---

## 4. Service Layer Contracts & Edge-Case Handling

### 4.1 `EnrollmentService`
- **`validate_enrollment(student_id, course_id)`**:
  1. Verifies course exists.
  2. Checks existing `Enrollment`: if `status in ('enrolled', 'passed')`, raises `EnrollmentError('errors.already_enrolled')` or `EnrollmentError('errors.already_passed')`.
  3. Checks active capacity: counts rows where `course_id == course.id` and `status == 'enrolled'`; if `>= course.capacity`, raises `EnrollmentError('errors.course_full')`.
  4. Checks prerequisite: if `course.prerequisite_id`, verifies student has an `Enrollment` with `course_id == course.prerequisite_id` and `status == 'passed'`.
  5. Checks time overlap across all `enrolled` courses on the same `day_of_week`: `new.start_time < old.end_time and new.end_time > old.start_time`.
  6. Checks credit cap: `sum(active_credits) + course.credits <= MAX_CREDITS_PER_TERM` (20).
- **`complete_enrollment(student_id, course_id)`**:
  - Re-validates all rules inside the transaction.
  - Generates a human-readable receipt reference (e.g., `GUP-2026-A1B2C3`).
  - If a `dropped` record already exists for `(student_id, course_id)`, updates it (`status='enrolled'`, `payment_status='paid'`, `receipt_ref=...`, `registered_at=utcnow()`) instead of inserting a duplicate.
- **`drop_course(student_id, course_id)`**:
  - Rejects if no enrollment exists or if `status == 'passed'` (`EnrollmentError('errors.cannot_drop_passed')`).
  - Sets `status = 'dropped'` and commits.
- **`update_student_status(enrollment_id, new_status, actor)`**:
  - Verifies `actor` is `admin` or the course's assigned `instructor`.
  - Allows transitioning between `enrolled` and `passed`.

### 4.2 `CourseService`
- **`detect_prerequisite_cycle(course_id, prerequisite_id)`**: Walks the ancestor chain (`prereq -> prereq.prerequisite`) and raises `ValidationError('errors.prerequisite_cycle')` if `course_id` is reached (including self-reference).
- **`list_courses(q=None, day=None, page=1, per_page=9)`**: Server-side search across `code`, `title_en`, `title_fa`, and instructor `full_name`, optional day filter, eager-loaded `instructor`, `prerequisite`, and active enrollment counts (no N+1 queries).

### 4.3 `ContentService`
- **Safe URL Validation**: Parses with `urllib.parse.urlparse`; requires `scheme in ('http', 'https')` and valid `netloc`. Provides safe YouTube/Aparat embed URL conversion helper; rejects `javascript:`, `data:`, `vbscript:`.
- **Secure File Upload**:
  - Checks extension against `{'.pdf', '.pptx', '.docx', '.zip'}`.
  - Reads the first 8 bytes and verifies **magic bytes**:
    - `.pdf` must start with `b'%PDF-'`
    - `.pptx`, `.docx`, `.zip` must start with `b'PK\x03\x04'` or `b'PK\x05\x06'`
  - Saves under `instance/uploads/<uuid4>.<ext>`.
  - On content delete or course delete, removes the file from disk if present.
- **Authorized File Download**: Verifies `actor.role == 'admin'`, OR (`actor.role == 'instructor'` and `course.instructor_id == actor.id`), OR (`actor.role == 'student'` and active/passed enrollment exists). Sends with `as_attachment=True`.

### 4.4 `ScheduleService`
- **`build_weekly_timetable(courses)`**:
  - Groups courses by `day_of_week` (`saturday`..`thursday`), sorted by `start_time`.
  - Calculates exact `total_hours` and `total_credits`.
  - Computes normalized CSS grid positioning (`top_pct`, `height_pct` across 08:00–20:00).
- **`generate_ics(courses, lang)`**:
  - Generates a valid RFC 5545 `VCALENDAR` string with weekly `RRULE:FREQ=WEEKLY;COUNT=16` `VEVENT` entries for each course (`SUMMARY`, `DTSTART`, `DTEND`, `DESCRIPTION`).

---

## 5. Security & Production Hardening
1. **CSRF Protection**: Global `CSRFProtect(app)` enabled; API blueprint read-only `GET` endpoints are unaffected; all HTML `POST` forms carry CSRF tokens.
2. **HTTP Security Headers** (`after_request` hook in `create_app`):
   - `X-Content-Type-Options: nosniff`
   - `X-Frame-Options: SAMEORIGIN`
   - `Referrer-Policy: strict-origin-when-cross-origin`
3. **Session Cookies**: `SESSION_COOKIE_HTTPONLY = True`, `SESSION_COOKIE_SAMESITE = 'Lax'`, `SESSION_COOKIE_SECURE = True` in `ProductionConfig`.
4. **Structured Logging**: Configures Python `logging` cleanly (stream handler with timestamp, level, module, message).
5. **Admin Safety**: Prevents self-deletion/self-demotion and prevents deleting/demoting the last remaining admin.

---

## 6. Bilingual UI & Design System (FA / EN)
- **RTL/LTR Native**:
  - `fa`: `<html lang="fa" dir="rtl">`, Bootstrap 5.3 RTL CSS, `Vazirmatn` font.
  - `en`: `<html lang="en" dir="ltr">`, Bootstrap 5.3 LTR CSS, `Inter` + `Plus Jakarta Sans` fonts.
- **Cohesive Academic Palette** (in `static/css/design-system.css`):
  - Primary Academic Navy/Cobalt (`#1d4ed8` / `#1e3a8a`), Accent Teal (`#0d9488`), Crisp Light Surface (`#f8fafc`), Pure White Cards (`#ffffff`) with clean 1px borders (`#e2e8f0`), Slate typography (`#0f172a` / `#475569`).
- **Clean UX**: Zero inline 500-line `<style>` blocks, zero gimmicky confetti/bouncing logos, reusable Jinja macros (`macros/ui.html`), accessible focus states, responsive weekly timetable grid (desktop grid + mobile day cards).
