
# Task Management API

A production-ready REST API for managing users, tasks, and role-based access control — built with **FastAPI**, **PostgreSQL**, **SQLAlchemy (async)**, **Alembic**, and **JWT authentication**.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Tech Stack](#tech-stack)
3. [Project Structure](#project-structure)
4. [Database Design](#database-design)
5. [RBAC Permissions](#rbac-permissions)
6. [Status Workflow](#status-workflow)
7. [Setup Instructions](#setup-instructions)
   - [Docker (recommended)](#docker-recommended)
   - [Local (manual)](#local-manual)
8. [Environment Variables](#environment-variables)
9. [Running Migrations](#running-migrations)
10. [API Usage Guide](#api-usage-guide)
11. [Running Tests](#running-tests)
12. [Assumptions & Limitations](#assumptions--limitations)

---

## Architecture Overview

```
HTTP Request
    │
    ▼
FastAPI Router (app/api/v1/)
    │  Input validated by Pydantic schemas
    ▼
Dependency Layer (app/utils/deps.py)
    │  JWT decoded → User fetched → Role enforced
    ▼
Service Layer (app/services/)
    │  Business logic, RBAC checks, status transitions
    ▼
ORM Models (app/models/)
    │  SQLAlchemy async mapped classes
    ▼
PostgreSQL via asyncpg
```

**Key design principles:**
- Routes are thin — they validate, call a service, return a schema
- All business logic lives in services, not route handlers
- RBAC is enforced both at the dependency level (`require_roles`) and inside services for fine-grained checks
- Status transitions are encoded as a pure data structure (`VALID_STATUS_TRANSITIONS`) for easy testing and extension
- Custom exception hierarchy maps cleanly to HTTP status codes

---

## Tech Stack

| Component        | Choice                       |
|------------------|------------------------------|
| Framework        | FastAPI 0.111                |
| ASGI Server      | Uvicorn                      |
| Database         | PostgreSQL 16                |
| ORM              | SQLAlchemy 2.0 (async)       |
| Driver           | asyncpg                      |
| Migrations       | Alembic                      |
| Auth             | python-jose (JWT) + bcrypt   |
| Validation       | Pydantic v2                  |
| Containerisation | Docker + Docker Compose      |
| Testing          | pytest-asyncio + HTTPX       |

---

## Project Structure

```
task_management/
├── app/
│   ├── api/
│   │   └── v1/
│   │       ├── endpoints/
│   │       │   ├── auth.py       # /auth/register, /auth/login, /auth/refresh
│   │       │   ├── users.py      # /users/me, /users (admin), /users/{id}
│   │       │   └── tasks.py      # Full task CRUD + status + assign
│   │       └── router.py         # Aggregates all endpoint routers
│   ├── core/
│   │   ├── config.py             # Pydantic-settings; single source of truth
│   │   ├── enums.py              # RoleName, TaskStatus, VALID_STATUS_TRANSITIONS
│   │   ├── exceptions.py         # Typed HTTP exception hierarchy
│   │   └── security.py           # bcrypt hashing + JWT encode/decode
│   ├── db/
│   │   ├── base.py               # SQLAlchemy DeclarativeBase
│   │   ├── session.py            # Async engine + session factory + get_db dep
│   │   └── init_db.py            # Startup seeder (roles + first admin)
│   ├── models/
│   │   ├── role.py               # roles table
│   │   ├── user.py               # users table
│   │   └── task.py               # tasks table
│   ├── schemas/
│   │   ├── auth.py               # Token request/response schemas
│   │   ├── common.py             # PaginatedResponse, MessageResponse
│   │   ├── role.py               # RoleResponse
│   │   ├── task.py               # Task CRUD + filter schemas
│   │   └── user.py               # User register/login/response schemas
│   ├── services/
│   │   ├── auth_service.py       # register, login, refresh
│   │   ├── role_service.py       # seed + lookup roles
│   │   ├── task_service.py       # full task business logic + RBAC
│   │   └── user_service.py       # user CRUD
│   ├── utils/
│   │   ├── deps.py               # CurrentUser dep + require_roles factory
│   │   └── pagination.py         # Generic paginate() helper
│   └── main.py                   # App factory, lifespan, CORS, error handlers
├── alembic/
│   ├── versions/
│   │   └── 001_initial.py        # Full schema migration
│   ├── env.py                    # Async Alembic env (reads settings.DATABASE_URL)
│   └── script.py.mako
├── tests/
│   ├── conftest.py               # Session-scoped SQLite fixtures, token helpers
│   ├── unit/
│   │   ├── test_security.py      # bcrypt + JWT unit tests
│   │   └── test_status_transitions.py
│   └── integration/
│       ├── test_auth.py          # Register, login, refresh, guard tests
│       ├── test_rbac.py          # Role permission enforcement tests
│       └── test_tasks.py         # Task CRUD, status workflow, delete guard
├── .env.example
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── pytest.ini
└── requirements.txt
```

---

## Database Design

### Entity-Relationship

```
┌──────────┐        ┌──────────┐        ┌───────────────────┐
│  roles   │        │  users   │        │      tasks        │
├──────────┤        ├──────────┤        ├───────────────────┤
│ id (PK)  │◄───────│ role_id  │   ┌───►│ id (PK)           │
│ name     │        │ id (PK)  │   │    │ title             │
│ desc     │        │ full_name│◄──┘    │ description       │
│ created  │        │ email    │◄──┐    │ status (enum)     │
│ updated  │        │ hashed_pw│   │    │ due_date          │
└──────────┘        │ is_active│   └────│ assigned_to (FK)  │
                    │ created  │        │ created_by (FK)   │
                    │ updated  │        │ created_at        │
                    └──────────┘        │ updated_at        │
                                        └───────────────────┘
```

### Relationships

| FK column              | References   | On Delete   |
|------------------------|--------------|-------------|
| `users.role_id`        | `roles.id`   | RESTRICT    |
| `tasks.assigned_to`    | `users.id`   | SET NULL    |
| `tasks.created_by`     | `users.id`   | RESTRICT    |

### Indexes

All FK columns and frequently-filtered columns (`email`, `status`, `title`) are indexed.

---

## RBAC Permissions

| Action                     | ADMIN | MANAGER         | USER        |
|----------------------------|-------|-----------------|-------------|
| View all users             | ✅    | ❌              | ❌          |
| View own profile           | ✅    | ✅              | ✅          |
| Create task                | ✅    | ✅              | ❌          |
| View all tasks             | ✅    | ❌              | ❌          |
| View own created/assigned  | ✅    | ✅              | ✅ (assigned only) |
| Update task fields         | ✅    | ✅ (own tasks)  | ❌          |
| Update task status         | ✅    | ✅ (own tasks)  | ✅ (assigned only) |
| Assign task                | ✅    | ✅ (own tasks)  | ❌          |
| Delete task                | ✅    | ❌              | ❌          |

---

## Status Workflow

```
PENDING ──► IN_PROGRESS ──► COMPLETED
                                │
                          (terminal — no further transitions)
```

Invalid transitions (e.g. PENDING → COMPLETED, COMPLETED → PENDING) return `422 Unprocessable Entity`.

---

## Setup Instructions

### Docker (recommended)

```bash
# 1. Clone and enter directory
git clone <repo-url>
cd task_management

# 2. Create .env from example
cp .env.example .env
# Edit SECRET_KEY and admin credentials as needed

# 3. Start everything (DB + migrate + API)
docker compose up --build

# API is now running at http://localhost:8000
# Interactive docs: http://localhost:8000/docs
```

### Local (manual)

**Prerequisites:** Python 3.12+, PostgreSQL 14+

```bash
# 1. Create virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit DATABASE_URL to point to your local Postgres instance

# 4. Run migrations
alembic upgrade head

# 5. Start the server
uvicorn app.main:app --reload --port 8000
```

---

## Environment Variables

| Variable                    | Required | Default              | Description                         |
|-----------------------------|----------|----------------------|-------------------------------------|
| `DATABASE_URL`              | ✅       | —                    | `postgresql+asyncpg://user:pw@host/db` |
| `SECRET_KEY`                | ✅       | (change me)          | Min 32 chars; used to sign JWTs     |
| `ALGORITHM`                 | ❌       | `HS256`              | JWT algorithm                       |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | ❌     | `30`                 | Access token TTL                    |
| `REFRESH_TOKEN_EXPIRE_DAYS` | ❌       | `7`                  | Refresh token TTL                   |
| `FIRST_ADMIN_EMAIL`         | ❌       | `admin@example.com`  | Seeded on startup                   |
| `FIRST_ADMIN_PASSWORD`      | ❌       | `Admin@1234`         | **Change in production**            |
| `FIRST_ADMIN_NAME`          | ❌       | `System Admin`       | Display name for seeded admin       |
| `DEBUG`                     | ❌       | `true`               | Enables SQL echo and permissive CORS |

---

## Running Migrations

```bash
# Apply all migrations
alembic upgrade head

# Roll back one step
alembic downgrade -1

# Generate a new migration after model changes
alembic revision --autogenerate -m "add column X"

# View migration history
alembic history
```

---

## API Usage Guide

### Base URL

```
http://localhost:8000/api/v1
```

### Interactive docs

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

---

### Authentication

#### Register

```http
POST /auth/register
Content-Type: application/json

{
  "full_name": "Jane Doe",
  "email": "jane@example.com",
  "password": "Secure1pass"
}
```

Password rules: min 8 chars, at least one uppercase, one lowercase, one digit.

Response `201`:
```json
{
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "token_type": "bearer",
  "user": { "id": 1, "email": "jane@example.com", "role": { "name": "USER" }, ... }
}
```

#### Login

```http
POST /auth/login
Content-Type: application/json

{
  "email": "jane@example.com",
  "password": "Secure1pass"
}
```

#### Refresh access token

```http
POST /auth/refresh
Content-Type: application/json

{ "refresh_token": "<refresh_jwt>" }
```

---

### Using protected endpoints

All protected routes require:

```
Authorization: Bearer <access_token>
```

---

### Users

| Method | Path           | Role     | Description             |
|--------|----------------|----------|-------------------------|
| GET    | `/users/me`    | Any      | Get own profile         |
| PATCH  | `/users/me`    | Any      | Update own display name |
| GET    | `/users`       | ADMIN    | List all users (paged)  |
| GET    | `/users/{id}`  | ADMIN    | Get user by ID          |
| PATCH  | `/users/{id}`  | ADMIN    | Update user             |
| DELETE | `/users/{id}`  | ADMIN    | Deactivate user         |

---

### Tasks

| Method | Path                      | Role             | Description                          |
|--------|---------------------------|------------------|--------------------------------------|
| POST   | `/tasks`                  | ADMIN, MANAGER   | Create a task                        |
| GET    | `/tasks`                  | Any              | List tasks (scoped by role)          |
| GET    | `/tasks/{id}`             | Any              | Get single task (scoped by role)     |
| PATCH  | `/tasks/{id}`             | ADMIN, MANAGER   | Update title/description/due_date    |
| PATCH  | `/tasks/{id}/status`      | Any              | Advance status (validated transition)|
| PATCH  | `/tasks/{id}/assign`      | ADMIN, MANAGER   | Assign to a user                     |
| DELETE | `/tasks/{id}`             | ADMIN            | Delete task                          |

#### Create task

```http
POST /tasks
Authorization: Bearer <admin_or_manager_token>
Content-Type: application/json

{
  "title": "Write unit tests",
  "description": "Cover services layer",
  "due_date": "2026-06-30",
  "assigned_to": 3
}
```

#### Filter / search tasks

```
GET /tasks?status=PENDING&search=tests&page=1&page_size=10
```

ADMIN may also filter by `assigned_to=<user_id>`.

#### Update status

```http
PATCH /tasks/5/status
Authorization: Bearer <token>
Content-Type: application/json

{ "status": "IN_PROGRESS" }
```

#### Paginated response format

```json
{
  "data": [ { "id": 1, "title": "...", "status": "PENDING", ... } ],
  "meta": { "total": 42, "page": 1, "page_size": 20, "total_pages": 3 }
}
```

---

## Running Tests

Tests use an **in-memory SQLite** database — no Postgres required.

```bash
# All tests
pytest

# Unit tests only
pytest tests/unit/ -v

# Integration tests only
pytest tests/integration/ -v

# With coverage report
pytest --cov=app --cov-report=term-missing
```

**Test suite coverage:**

| Area                       | Tests |
|----------------------------|-------|
| JWT encode/decode          | 4     |
| Status transition logic    | 5     |
| Auth endpoints             | 7     |
| RBAC enforcement           | 6     |
| Task CRUD + workflow       | 9     |
| **Total**                  | **31** |

---

## Assumptions & Limitations

- **Role assignment:** Roles cannot be changed via the API; the seeded admin must manually update `role_id` in the database to promote users. A future `/admin/users/{id}/role` endpoint would address this.
- **Refresh token revocation:** Refresh tokens are stateless JWTs. There is no blacklist/revocation store. Adding Redis to track revoked tokens is left as a bonus enhancement.
- **Soft deletes:** Users are deactivated (`is_active=False`) rather than hard-deleted to preserve task history. Tasks are hard-deleted (ADMIN only).
- **Password reset:** Not implemented; outside scope of the task.
- **Email verification:** Not implemented.
- **SQLite in tests:** The test suite uses SQLite instead of Postgres for zero-dependency CI. The production-specific `taskstatus` PostgreSQL enum is handled via a string column in SQLite automatically by SQLAlchemy.
- **Pagination on `/users`:** Implemented in-memory (fetch all, slice). For very large user tables, switch to DB-level `LIMIT/OFFSET` (see `utils/pagination.py`).

