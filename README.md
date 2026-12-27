# Guilan Course Portal (v2.1)

[![CI](https://github.com/Yasinnmt/guilan-course-portal/actions/workflows/ci.yml/badge.svg)](https://github.com/Yasinnmt/guilan-course-portal/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.13-0f5e45?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-111615?logo=flask&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-b45309)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql&logoColor=white)
![Coverage](https://img.shields.io/badge/Pytest-39%20passed%20%7C%2086%25%20cov-047857)

A production-structured, bilingual (**Persian RTL / English LTR**) university course registration, academic term management, smart waitlist, and instructional material platform built for the **University of Guilan**.

> **Engineering Refactor Story (`v1.0-legacy` → `v2.1`)**: This repository began as an early university Flask prototype (preserved at tag `v1.0-legacy`). Version `2.1` is a ground-up architectural and security refactor introducing layered services, SQLAlchemy 2.0 integrity, row-locked concurrency control, Redis-backed rate limiting, an immutable audit trail, bilingual RTL/LTR UI, and automated testing.

---

## Architecture

The application implements the **Flask Application Factory** pattern with strict **Layered Separation**. Both Server-Side Rendered (SSR) HTML Blueprints and the versioned JSON REST API (`/api/v1`) reuse the exact same Domain Service Layer — zero business logic lives inside route handlers.

```mermaid
flowchart LR
    Browser["Web UI (Bento & Sidebar App Shell · FA/EN · Light/Dark)"] --> SSR["SSR Blueprints (core, auth, admin, instructor, student)"]
    Client["API Clients / Health Checks"] --> API["REST API (/api/v1)"]
    SSR --> Guards["CSRFProtect · Flask-Limiter · @role_required · CSP · ProxyFix"]
    API --> Guards
    Guards --> Services["Domain Services (Auth, Course, Enrollment, Waitlist, Content, Term, Audit, Notification, Schedule, Analytics)"]
    Services --> Models["SQLAlchemy 2.0 Models"]
    Models --> DB[("PostgreSQL 16 (Prod) / SQLite (Dev & Test)")]
    Guards --> Redis[("Redis 7 (Rate Limit Store)")]
    Services --> Files["instance/uploads/ (Private Storage)"]
```

Further documentation:
- Product Requirements & RBAC Spec: [docs/PRD.md](docs/PRD.md)
- Technical Architecture & Schema Design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

---

## Key Features & Engineering Highlights

### 1. Role-Based Workspaces (RBAC)
Public registration strictly creates `student` accounts server-side. Administrators can provision `instructor` and `admin` accounts directly from User Management or via CLI (`flask create-admin`).

| Role | Workspace Capabilities |
| :--- | :--- |
| **Administrator** | Real-time KPI Analytics Dashboard (SVG Capacity Gauge & Bullet Utilization Bars), Bilingual Course CRUD with prerequisite cycle detection, direct User Provisioning & Role Management (self-delete & last-admin protected), **Academic Term Management** (active term & registration window toggles), and **Immutable Audit Log Viewer** (`/admin/audit-logs`). |
| **Instructor** | Teaching Dashboard & Weekly Timetable + `.ics` export, Course Student Roster & Grading (`Enrolled` ↔ `Passed`), and Course Material Publishing (lecture notes, validated YouTube/Aparat video links, magic-byte verified PDF/slide uploads). |
| **Student** | Searchable, filterable, paginated Course Catalog with live prerequisite status pills (`Prerequisite Met` / `Requires CS101`) & Quick-Inspect Modal, Smart Enrollment + Simulated Checkout, **FIFO Waitlist with Automatic Promotion**, **In-App Bell Notifications**, Visual Weekly Timetable with SVG Credit Ring, and RFC 5545 **`.ics` Calendar Export**. |

### 2. Academic Domain Engine & Concurrency Safety
- **Prerequisite Enforcement & Graph Cycle Detection**: Self-referential foreign-key prerequisites (`Course.prerequisite_id`) block circular chains (`A → B → A`) on creation/edit and require `status == 'passed'` before enrollment.
- **Exact Schedule Overlap & Credit Cap**: Native `Time` columns detect overlapping classes on the same weekday and enforce a configurable semester credit limit (`MAX_CREDITS_PER_TERM=20`).
- **Concurrency Row Locking**: Uses `SELECT ... FOR UPDATE` on PostgreSQL inside `complete_enrollment()` and `drop_course()` to prevent last-seat race conditions under multi-worker Gunicorn deployments.
- **Smart Waitlist + Auto-Promotion**: When a full course receives a drop, the earliest eligible FIFO waitlisted student is automatically enrolled (`GUP-WL-...`), logged in `audit_logs`, and alerted via a dynamic bilingual in-app notification.
- **Safe Enrollment Lifecycle**: Dropping an active course frees the seat cleanly and supports later re-enrollment without violating unique constraints; dropping a `passed` course is strictly blocked.
- **Zero N+1 Queries**: List views use `joinedload` / `selectinload` and batched `GROUP BY` seat count aggregates.

### 3. Security Hardening
| Layer | Implementation |
| :--- | :--- |
| **CSRF & Auth** | Global `CSRFProtect` on all state-changing `POST` forms (including `POST /logout`), Werkzeug 3.x scrypt hashes (`String(256)`), generic login error messages, safe `next` redirect validation (`is_safe_redirect_url` blocking `//evil.com`). |
| **Rate Limiting & Headers** | `Flask-Limiter` (10 req/min on `/login` and `/register`, Redis-backed in production), `Werkzeug ProxyFix`, `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, and `HttpOnly`/`SameSite=Lax` cookies. |
| **Private File Uploads** | Extension allowlist (`.pdf`, `.pptx`, `.docx`, `.zip`), 10 MB limit, **binary magic-byte header verification** (`%PDF-`, `PK\x03\x04`), UUID storage outside `static/`, authorization-checked `as_attachment=True` downloads, and disk cleanup on deletion. |
| **Auditability & Feature Flags** | Immutable `audit_logs` table recording actor, IP, UTC timestamp, and target across sensitive mutations. Demo quick-login cards are controlled via `ENABLE_DEMO_ACCOUNTS` (`False` by default in `ProductionConfig`). |

### 4. Design System & Bilingual UX
- **Distinctive Identity**: *Caspian Forest & Editorial Parchment* palette tailored for the University of Guilan, with full **Light & Dark Mode** persistence.
- **True Bilingual i18n (`fa` RTL / `en` LTR)**: Instant language switcher with Bootstrap 5.3 RTL/LTR, `Vazirmatn` (Persian numerals `ss01`) / `Instrument Serif` + `Plus Jakarta Sans` + `Inter` + `JetBrains Mono`, bilingual course titles/descriptions, and automated key-parity tests.
- **Modern Interactions**: `Ctrl+K` Spotlight Command Palette, floating auto-dismiss toast stack, accessible custom confirmation modal (zero native `window.confirm`), quick-inspect course modal, top route progress bar, and full `prefers-reduced-motion` support.

---

## REST API (`/api/v1`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/v1/health` | Public | Application version and live database connectivity check |
| `GET` | `/api/v1/courses` | Public | Paginated course catalog (`?q=`, `?day=`, `?page=`, `?per_page=`, `?lang=`) |
| `GET` | `/api/v1/courses/<id>` | Public | Detailed course metadata, seat availability, and prerequisite info |
| `GET` | `/api/v1/me/schedule` | Session | Authenticated student or instructor weekly schedule, credits, and hours |

---

## Quick Start

### Option A: Local Development (SQLite)

```bash
# 1. Clone repository & create virtual environment
git clone https://github.com/Yasinnmt/guilan-course-portal.git
cd guilan-course-portal
python -m venv .venv

# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

# 2. Install dependencies & configure environment
pip install -r requirements.txt
cp .env.example .env

# 3. Run Alembic migrations & seed University of Guilan demo data
flask --app app.py db upgrade
flask --app app.py seed

# 4. Launch development server
flask --app app.py run --debug
```

Open `http://127.0.0.1:5000` in your browser.

### Option B: One-Click Cloud Deploy on Render (Free Tier + PostgreSQL)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Yasinnmt/guilan-course-portal)

This repository ships a complete [`render.yaml`](render.yaml) Infrastructure-as-Code Blueprint that automatically provisions a free **PostgreSQL** database and builds the Docker container with automatic Alembic migrations (`flask db upgrade`), demo data seeding, HTTPS proxy support, and `/api/v1/health` checks.

### Option C: Production Stack (Docker Compose — PostgreSQL 16 + Redis 7 + Gunicorn)

```bash
docker compose up --build -d
```

The container entrypoint automatically runs `flask db upgrade`, connects to **PostgreSQL 16** (with row-level locking) and **Redis 7** (rate limiting), serves via multi-worker **Gunicorn** on port `8000`, and monitors health at `http://localhost:8000/api/v1/health`.

### Demo Credentials (Development / Demo Mode)
When `ENABLE_DEMO_ACCOUNTS=true`, `/login` includes one-click role cards for quick evaluation:

| Role | Email | Password | Seeded State |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin@guilan.ac.ir` | `Admin@1234` | Full admin, terms & audit log access |
| **Instructor** | `rezaei@guilan.ac.ir` | `Instructor@1234` | Teaches CS101, CS201, CS210, CS315 |
| **Student** | `yasin@guilan.ac.ir` | `Student@1234` | Passed CS101 & MATH101; enrolled in CS201 & CS210 |
| **Student** | `sara@guilan.ac.ir` | `Student@1234` | Enrolled in CS101 (great for testing prerequisite locks) |

---

## Testing & Code Quality

```bash
# Lint with Ruff
ruff check .

# Run full pytest suite with coverage report
pytest --cov=courseapplication --cov-report=term-missing -v
```

- **Test Suite**: 39 automated tests covering authentication, RBAC matrix, course CRUD & cycle detection, enrollment rules (capacity, prerequisites, time conflicts, credit caps, drop/re-enroll, term registration windows), FIFO waitlist auto-promotion, bilingual notifications, immutable audit logs, magic-byte file security, `.ics` export, REST API endpoints, and `en.json`/`fa.json` translation parity.
- **CI/CD**: Automated GitHub Actions workflow in [.github/workflows/ci.yml](.github/workflows/ci.yml) runs `ruff check .` and `pytest --cov` on every push and pull request.

---

## Author

Developed and architected by **Yasin Nemati** — Computer Science, University of Guilan.
