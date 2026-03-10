# Repository Structure

This file replaces the older `folder structure.txt` note.

## Current Top-Level Layout

```text
Skillsync/
  app/                 Flask application package
  migrations/          Alembic migration history
  tests/               Pytest suite
  tools/               Local helper scripts
  instance/            Runtime-writable local data and private uploads
  run.py               Local development runner
  wsgi.py              WSGI entrypoint
  gunicorn.conf.py     Gunicorn settings
  requirements.txt     Python dependencies
  env.example          Example local environment variables
  README.md            Project setup and deployment notes
```

## App Package Highlights

```text
app/
  __init__.py          App factory and configuration
  extensions.py        Flask extension instances
  models.py            SQLAlchemy models
  blueprints/          Route groups by feature/role
  services/            Service-layer helpers
  utils/               Access-control helpers
  templates/           Jinja templates
  static/              CSS, JS, images
```

## Notes

- `instance/` is runtime data, not source code.
- `index.html` is currently required because other templates extend it; it is not conceptually required if layout inheritance is simplified later.
- Generated folders such as `.venv`, `__pycache__`, `.pytest_cache`, and `.ruff_cache` are not part of the application source.
