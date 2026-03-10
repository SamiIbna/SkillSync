# SkillSync

SkillSync is a Flask app for student and SME micro-internships. The current codebase includes separate student, SME, admin, engagement, and helpbot flows, plus certificate verification and password reset support.

## Stack

- Python 3.12
- Flask 3
- Flask-Login
- Flask-SQLAlchemy
- Flask-Migrate / Alembic
- Flask-WTF / CSRF
- Flask-Limiter
- Jinja templates + custom CSS/JS

## Runtime Entry Points

- Local dev: [`run.py`](run.py)
- WSGI / production entrypoint: [`wsgi.py`](wsgi.py)
- Gunicorn config: [`gunicorn.conf.py`](gunicorn.conf.py)

The app uses an app factory in [`app/__init__.py`](app/__init__.py).

## Main App Areas

- `app/blueprints/main`: home page, public projects, legal pages, newsletter, certificate verification
- `app/blueprints/auth`: login, registration, logout, forgot/reset password, account deletion
- `app/blueprints/student`: student dashboard, profile, CV upload, matching, applications, certificates
- `app/blueprints/sme`: SME dashboard, company profile, project posting, applicant review, feedback
- `app/blueprints/admin`: separate admin login and moderation dashboard
- `app/blueprints/engagement`: selected-project workflow, chat, attachments, completion, certificate request
- `app/blueprints/helpbot`: help assistant API endpoints

## Local Setup

1. Create a virtual environment and install dependencies.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

2. Copy [`env.example`](env.example) to `.env` and edit local values.

```powershell
Copy-Item env.example .env
```

`.env` is for local development only. Do not commit real secrets.

3. Apply database migrations.

```powershell
.\.venv\Scripts\python.exe -m flask --app wsgi:app db upgrade
```

4. Start the app.

```powershell
.\.venv\Scripts\python.exe run.py
```

Default local URL:

- `http://127.0.0.1:5000/`

## Admin Access

Admin routes use a separate login flow from standard users.

- Admin login: `http://127.0.0.1:5000/_control-panel/login`
- Admin dashboard: `http://127.0.0.1:5000/_control-panel/dashboard`

The admin path is configurable with `ADMIN_PATH` and `ADMIN_PREFIX`. If `ADMIN_REQUIRE_KEY=1`, the admin login form also requires `ADMIN_KEY` and the admin session is time-limited by `ADMIN_SESSION_TTL_SECONDS`.

## Environment Variables

Common local settings are in [`env.example`](env.example). The full config surface is loaded in [`app/__init__.py`](app/__init__.py).

Core:

- `APP_ENV`
- `SECRET_KEY`
- `DATABASE_URL`
- `TRUST_PROXY`
- `SESSION_COOKIE_SAMESITE`

Uploads and storage:

- `UPLOAD_FOLDER`
- `MAX_CONTENT_LENGTH`
- `CV_MAX_FILE_BYTES`
- `CV_RETENTION_DAYS`
- `PRIVATE_UPLOAD_DIR`
- `CHAT_ALLOWED_EXTENSIONS`
- `STORAGE_PROVIDER`
- `S3_BUCKET`
- `S3_REGION`

AI and helpbot:

- `LMSTUDIO_BASE_URL`
- `LMSTUDIO_CHAT_ENDPOINT`
- `LMSTUDIO_MODEL`

Mail and password reset:

- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `SMTP_USE_TLS`
- `MAIL_FROM`
- `MAIL_FROM_NAME`
- `PASSWORD_RESET_TTL_MINUTES`

Admin and moderation:

- `ADMIN_PATH`
- `ADMIN_PREFIX`
- `ADMIN_REQUIRE_KEY`
- `ADMIN_KEY`
- `ADMIN_ALLOWED_IPS`
- `ADMIN_SESSION_TTL_SECONDS`
- `ADMIN_PENDING_PROJECT_HOURS`
- `ADMIN_ENGAGEMENT_STALE_DAYS`
- `ADMIN_SUBMITTED_WAIT_HOURS`
- `ADMIN_CERTREQ_PENDING_HOURS`
- `ADMIN_CERT_APPROVED_MISSING_HOURS`

Pagination and rate limiting:

- `PER_PAGE`
- `RATELIMIT_STORAGE_URI`

Observability:

- `SENTRY_DSN`

## Database and Migrations

This repository already contains Alembic migrations under [`migrations/`](migrations).

Use:

```powershell
.\.venv\Scripts\python.exe -m flask --app wsgi:app db upgrade
```

Do not run `flask db init` on this repo unless you are intentionally replacing the existing migration setup.

Fresh empty-database bootstrap has been verified against a brand-new SQLite database with the checked-in migration chain.

## Tests and Verification

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The test suite uses an in-memory SQLite database configured in [`tests/conftest.py`](tests/conftest.py).

## Deployment Notes

- `SECRET_KEY` must be set in production.
- Replace SQLite with a managed database for real deployment.
- Keep `instance/` writable for local/private upload storage unless storage is moved to S3.
- Use `wsgi.py` with Gunicorn or another WSGI server for deployment.
- `UPLOAD_FOLDER` stores CV files and `PRIVATE_UPLOAD_DIR` stores engagement/chat attachments.
- `instance/skillsync.db` is not required in the repo. Fresh environments can create a new local SQLite file by running `flask db upgrade`.
