# SkillSync

SkillSync is a Flask web app that connects university students with SMEs through short, skills-based micro-internships.

## What It Does

- Student and SME registration/login
- Public project browsing
- Student dashboard, project matching, applications, notifications, certificates
- SME dashboard, project posting, applicant review, feedback
- Admin dashboard for user/project moderation
- Optional local AI integration (LM Studio) for CV skill extraction

## Tech Stack

- Python 3.12
- Flask 3
- Flask-Login
- Flask-SQLAlchemy (SQLite by default)
- Flask-Limiter
- Jinja2 templates + custom CSS/JS

## Project Structure

```text
app/
  blueprints/
    auth/
    main/
    student/
    sme/
    admin/
  templates/
  static/
  models.py
  __init__.py
run.py
requirements.txt
.env
```

## Quick Start (Windows / PowerShell)

1. Create and activate virtual environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

2. Configure environment

Create `.env` in project root. Example:

```env
SECRET_KEY=dev-secret-change-me
ADMIN_PREFIX=/_control-panel-9f3a
ADMIN_KEY=replace-with-your-own-secret
ADMIN_REQUIRE_KEY=1
ADMIN_ALLOWED_IPS=
DATABASE_URL=sqlite:///skillsync.db
LMSTUDIO_BASE_URL=http://127.0.0.1:1234
STORAGE_PROVIDER=local
S3_BUCKET=
S3_REGION=us-east-1
MAX_CONTENT_LENGTH=5242880
CV_MAX_FILE_BYTES=2097152
CV_RETENTION_DAYS=180
PER_PAGE=10
RATELIMIT_STORAGE_URI=memory://
```

3. Run the app

```powershell
.\.venv\Scripts\python.exe run.py
```

App URL:

- `http://127.0.0.1:5000/`

## Admin Access

If `ADMIN_REQUIRE_KEY=1`, admin routes require both:

- Admin user login
- Admin key in URL (`?k=...`) or `X-ADMIN-KEY` header

Admin dashboard route format:

```text
http://127.0.0.1:5000/_control-panel-9f3a/dashboard?k=<ADMIN_KEY>
```

Recommended login URL when key gate is enabled:

```text
http://127.0.0.1:5000/login?k=<ADMIN_KEY>
```

## Demo Accounts (Local Dev)

If you seed users in your local database, example credentials used during development were:

- Student: `student.demo@skillsync.local` / `Student@12345`
- SME: `sme.demo@skillsync.local` / `SME@12345`
- Admin: `admin.demo@skillsync.local` / `Admin@12345`

Do not use these in production.

## LM Studio Integration

Set:

```env
LMSTUDIO_BASE_URL=http://127.0.0.1:1234
```

Then start LM Studio local server and load a model. Skill extraction and AI endpoints will use this URL.

## Security Notes

- Do not commit real `.env` secrets.
- Keep `ADMIN_KEY` strong and private.
- Use `ADMIN_ALLOWED_IPS` in production.
- Use HTTPS and secure cookies in deployed environments.

## Common Issues

### 1) PowerShell blocks venv activation

Use:

```powershell
.\.venv\Scripts\python.exe run.py
```

(or set process execution policy temporarily).

### 2) Admin route returns 404

With key gate enabled, include `?k=<ADMIN_KEY>` in admin URLs.

### 3) Login returns to home for admin

Use login URL with key:

```text
/login?k=<ADMIN_KEY>
```

## Deployment Notes

- `wsgi.py` and `gunicorn.conf.py` are included.
- Replace SQLite with managed DB for production.
- Set production-safe env vars and disable debug mode.

## License

For academic/project use unless otherwise specified by the repository owner.
