# SkillSync

SkillSync is a final-year university project built as a Flask web app for short, skills-based micro-internships.

The project explores how university students could find project opportunities from SMEs, apply for roles, receive notifications, and collect feedback or certificates after completion. It is an academic project, not a commercial platform.

## Intended Users

- Students looking for short project opportunities
- SMEs posting micro-internship projects
- Admin users moderating users and projects

## Supported Features

- Student and SME registration/login
- Public project browsing
- Student dashboard with project recommendations based on skill overlap
- Student profile editing and PDF CV upload
- Student applications, notifications, and certificate pages
- SME dashboard, project posting, applicant review, status updates, and feedback
- Admin dashboard for user and project moderation
- Optional local LM Studio integration for CV skill extraction

## My Contribution

This repository contains the Flask application structure, database models, blueprints, templates, services, styling, and setup documentation for the SkillSync project. The implementation covers the student, SME, admin, project, application, notification, feedback, certificate, storage, and skill-matching workflows shown in the codebase.

## Tech Stack

- Python 3.12
- Flask 3
- Flask-Login
- Flask-SQLAlchemy
- Flask-Limiter
- Jinja2 templates
- HTML, CSS, and JavaScript
- SQLite by default for local development
- Optional S3-compatible storage through `boto3`

## Project Structure

```text
app/
  blueprints/
    admin/
    auth/
    main/
    sme/
    student/
  services/
  static/
  templates/
  models.py
run.py
wsgi.py
gunicorn.conf.py
requirements.txt
.env.example
```

## Screenshots

The repository includes existing screenshots:

- `students_apply.png`
- `sme_post.png`
- `feedback_cert.png`

## Local Setup

1. Create and activate a virtual environment.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

2. Copy the example environment file.

```powershell
Copy-Item .env.example .env
```

3. Edit `.env` with local development values.

Do not commit real `.env` files, admin keys, production database URLs, S3 credentials, logs, databases, or uploaded CV files.

4. Run the app.

```powershell
.\.venv\Scripts\python.exe run.py
```

Local app URL:

```text
http://127.0.0.1:5000/
```

## Configuration

The app reads configuration from environment variables. See `.env.example` for safe placeholder values.

Admin routes are protected by an authenticated admin role and an optional key gate. Use your own private admin prefix and admin key in local or deployed environments.

## Demo Accounts

No real demo credentials are published in this README. If you seed users locally, use placeholder credentials such as:

```text
student@example.com / <your-password>
sme@example.com / <your-password>
admin@example.com / <your-password>
```

## Optional Local AI

The code includes local LM Studio integration for extracting skill tags from CV text. This requires a local OpenAI-compatible LM Studio server. If the local service is unavailable, the app shows a fallback or unavailable message rather than treating the AI feature as production infrastructure.

## Testing

No dedicated automated test files are currently included. The repository does include a GitHub Actions workflow that installs dependencies, runs a Python syntax check, and performs a basic Flask app-factory smoke check.

## Deployment Status

`wsgi.py` and `gunicorn.conf.py` are included for deployment-oriented setup, but no live deployment URL is documented in this repository. Treat the project as an academic prototype unless a deployment is separately confirmed.

## Current Limitations

- Built for academic demonstration and local development.
- SQLite is the default local database.
- Optional AI features depend on a local LM Studio service.
- Production deployment would require secure environment variables, HTTPS, production database/storage, and further operational review.

## License

For academic/project use unless otherwise specified by the repository owner.
