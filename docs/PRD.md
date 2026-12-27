# Product Requirements Document (PRD) — Guilan Course Portal (v2.0)

## 1. Product Vision & Goals
**Guilan Course Portal** is a production-structured, bilingual (**Persian RTL / English LTR**) university course management and registration platform built with Python 3.13 and Flask 3.x.

This v2.0 refactor transforms a fragile legacy prototype into a portfolio-grade engineering project that demonstrates clean layered architecture, strict academic domain enforcement, security hardening, REST API reuse, automated testing, and DevOps readiness.

### Primary Objectives
1. **Security-First Engineering**: Eliminate privilege escalation, missing RBAC, missing CSRF protection, hardcoded secrets, open redirects, unsafe URL injection, and spoofed file uploads.
2. **Real Academic Domain Rules**: Enforce foreign-key prerequisites (with cycle detection), exact schedule conflict detection, credit limits, safe drop/re-enroll lifecycle, and atomic capacity enforcement.
3. **True Bilingual Experience (FA / EN)**: Seamless RTL/LTR switching with localized UI, error messages, day names, and bilingual course titles/descriptions.
4. **Portfolio-Grade Capabilities**: Visual weekly timetable with `.ics` calendar export, Admin KPI analytics dashboard, shared-service REST API (`/api/v1`), Docker setup, GitHub Actions CI, and comprehensive `pytest` coverage.

---

## 2. User Roles & Permissions Matrix (RBAC)

Public registration **only** creates `student` accounts. `instructor` and `admin` accounts are managed exclusively by `admin` users or CLI commands (`flask seed`, `flask create-admin`).

| Capability | Guest | Student | Instructor | Admin |
| :--- | :---: | :---: | :---: | :---: |
| View Home / About / Switch Language (`fa` / `en`) | Yes | Yes | Yes | Yes |
| Public Register (Student only) / Login / Logout | Yes | Own | Own | Own |
| Update Own Profile & Change Password | No | Yes | Yes | Yes |
| Browse, Search, Filter & Paginate Courses | No | Yes | Yes | Yes |
| Enroll in Course (Validation + Payment Simulation) | No | Yes | No | No |
| Drop Active Course (Cannot drop `passed` courses) | No | Yes | No | No |
| Visual Weekly Timetable + `.ics` Calendar Export | No | Yes | Yes (Teaching) | No |
| View & Download Enrolled Course Materials | No | Enrolled/Passed | Own Courses | All |
| Create / Edit / Delete Course Materials | No | No | Own Courses | All |
| View Course Student Roster & Mark `passed`/`enrolled` | No | No | Own Courses | All |
| Admin Analytics Dashboard (KPIs & Fill Rates) | No | No | No | Yes |
| Create / Edit / Delete Courses & Assign Instructor | No | No | No | Yes |
| Manage Users (Search, Change Role, Safe Delete) | No | No | No | Yes |
| JSON API: `GET /api/v1/health`, `/api/v1/courses` | Yes | Yes | Yes | Yes |
| JSON API: `GET /api/v1/me/schedule` | No | Yes | Yes | No |

---

## 3. Functional Requirements

### 3.1 Authentication & Account Security
- **FR-AUTH-01**: Public signup collects `full_name`, `username`, `email`, and `password` (min 8 chars). Role is strictly hardcoded to `student` server-side.
- **FR-AUTH-02**: Login verifies credentials with generic error messages (preventing email enumeration) and validates `next` redirects against open-redirect payloads (`//evil.com`, `https://...`).
- **FR-AUTH-03**: Authenticated users can update profile fields (`full_name`, `username`, `email`) and change their password after verifying their current password.

### 3.2 Admin Dashboard, Course & User Management
- **FR-ADMIN-01 (Analytics Dashboard)**: Displays KPI cards (total students, instructors, courses, active enrollments, average seat fill rate) and top courses by enrollment.
- **FR-ADMIN-02 (Bilingual Course CRUD)**: Admin creates/edits/deletes courses with:
  - `code` (unique, uppercase normalized, e.g., `CS101`),
  - `title_en`, `title_fa`, `description_en`, `description_fa`,
  - `credits` (1–4), `tuition_fee` (>= 0), `capacity` (>= 1),
  - `instructor_id` (nullable FK to `User` with `role='instructor'`),
  - `day_of_week` (`saturday`–`thursday`), `start_time`, `end_time` (`end_time > start_time`),
  - optional `prerequisite_id` (self-referential FK; blocks self-reference and circular chains like A → B → A).
- **FR-ADMIN-03 (Safe Deletions & Role Safety)**:
  - Deleting a course cascades cleanly to enrollments and course contents (including removing uploaded files from disk) and sets dependent courses' `prerequisite_id` to `NULL`.
  - Admin **cannot** delete or demote themselves, and **cannot** demote/delete the last remaining admin.
  - Deleting or demoting an instructor who teaches courses sets `Course.instructor_id = NULL` (or warns clearly) without crashing foreign keys.

### 3.3 Smart Enrollment, Payment Simulation & Lifecycle (Student)
- **FR-ENROLL-01 (Pre-Payment Validation)**: `EnrollmentService.validate_enrollment()` verifies all rules before redirecting to payment:
  1. Student is not already `enrolled` or `passed` in the course.
  2. Course has available seats (`active_enrolled_count < capacity`).
  3. **Prerequisite**: If `course.prerequisite_id` is set, the student must hold an enrollment for that prerequisite with `status == 'passed'`.
  4. **Time Conflict**: No overlap with any `enrolled` course on the same `day_of_week` (`new.start_time < old.end_time and new.end_time > old.start_time`).
  5. **Credit Cap**: `current_enrolled_credits + course.credits <= MAX_CREDITS_PER_TERM` (default: 20).
- **FR-ENROLL-02 (Simulated Payment & Atomic Commit)**:
  - Displays course summary, schedule, credits, and tuition fee.
  - On `success`, re-runs all validation checks atomically before persisting.
  - **Re-Enrollment Support**: If the student previously `dropped` this course, reactivates that enrollment record cleanly (`status='enrolled'`, updated timestamp & receipt reference) instead of failing on unique constraints.
- **FR-ENROLL-03 (Drop Rules)**:
  - Students can drop an `enrolled` course (transitions `status` to `dropped`, freeing the seat immediately).
  - Students **cannot** drop a `passed` course.

### 3.4 Visual Weekly Timetable & Calendar Export
- **FR-SCHED-01**: Interactive responsive **Weekly Timetable** (Saturday–Thursday, 08:00–20:00) for students (enrolled courses) and instructors (teaching schedule), showing color-coded time blocks, course codes, credits, and quick actions.
- **FR-SCHED-02**: Accurate summary metrics: **Enrolled Courses**, **Credits (used / 20)**, and **Exact Weekly Hours** computed from `end_time - start_time`.
- **FR-SCHED-03 (iCalendar Export)**: One-click **Export `.ics`** button downloads a standards-compliant RFC 5545 `.ics` file for importing the weekly class schedule into Google Calendar, Apple Calendar, or Outlook.

### 3.5 Course Content Management (Instructor & Admin)
- **FR-CONTENT-01**: Instructors (for their assigned courses) and Admins (for all courses) can create, edit, and delete materials:
  - `text`: Course announcements / lecture notes.
  - `video`: Validated `http`/`https` URL only (safe YouTube/Aparat embed or safe external link; `javascript:` / `data:` blocked).
  - `file`: Real file upload (`.pdf`, `.pptx`, `.docx`, `.zip`, max 10 MB) validated by **both extension and magic bytes** (`%PDF-`, `PK\x03\x04`), stored with UUID filenames in `instance/uploads/`.
- **FR-CONTENT-02**: Downloads are served only through an authorization-checked endpoint (`admin`, assigned `instructor`, or `enrolled`/`passed` `student`) with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`.
- **FR-CONTENT-03**: Deleting a `file` content item also deletes its physical file from disk.

### 3.6 Bilingual Support (Persian & English)
- **FR-I18N-01**: Instant navbar toggle between Persian (`fa`, RTL) and English (`en`, LTR), persisted in session.
- **FR-I18N-02**: Dynamically switches `lang`/`dir` attributes, Bootstrap 5.3 RTL/LTR stylesheets, fonts (`Vazirmatn` vs `Inter`), localized course titles/descriptions, localized day/role labels, and all flash/validation messages.

### 3.7 RESTful JSON API (`/api/v1`)
- **FR-API-01**: `GET /api/v1/health` returns JSON health status (`status`, `database`, `version`) for container/CI checks.
- **FR-API-02**: `GET /api/v1/courses` returns paginated, filterable course catalog JSON (supporting `?q=`, `?day=`, `?page=`, `?per_page=`, `?lang=`).
- **FR-API-03**: `GET /api/v1/courses/<id>` returns detailed course metadata, seat availability, and prerequisite info.
- **FR-API-04**: `GET /api/v1/me/schedule` (authenticated) returns the current student's or instructor's structured weekly schedule, total credits, and weekly hours.

---

## 4. Non-Functional Requirements
- **Security**: Global `CSRFProtect`, Werkzeug scrypt password hashing (`String(256)`), HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), hardened session cookies, environment-driven secrets via `.env`.
- **Performance**: Zero N+1 queries on list views (`joinedload` / `selectinload`), server-side pagination for catalog and admin lists.
- **Compatibility**: Full Python 3.13 + SQLAlchemy 2.0 compatibility (using timezone-aware `datetime.now(timezone.utc)`—no deprecated `utcnow()`).
- **Quality & DevOps**:
  - `pytest` suite with >= 85% coverage across services, auth, RBAC, enrollment edge cases, file upload security, i18n, and API endpoints.
  - `ruff` linting passing cleanly.
  - `Dockerfile`, `docker-compose.yml`, and `.github/workflows/ci.yml`.
  - Clean `flask seed` CLI command populating realistic University of Guilan Computer Science courses, instructors, and demo students.

---

## 5. Out of Scope (v2.0)
- Live banking gateway integration (payment stays a realistic simulated checkout with receipt reference).
- Multi-semester GPA/transcript calculation.
- Real-time chat or external SMTP email sending.
