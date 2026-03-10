import json
import logging
import os
from datetime import timedelta

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import current_user, logout_user
from flask_wtf.csrf import CSRFError
from werkzeug.middleware.proxy_fix import ProxyFix

from .extensions import csrf, db, limiter, login_manager, migrate


class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
        }
        if hasattr(record, "request_id"):
            payload["request_id"] = record.request_id
        if hasattr(record, "path"):
            payload["path"] = record.path
        return json.dumps(payload, ensure_ascii=True)


def _as_bool(value: str, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _configure_logging(app: Flask):
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    app.logger.handlers.clear()
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO)


def _init_sentry(app: Flask):
    dsn = os.environ.get("SENTRY_DSN", "").strip()
    if not dsn:
        return
    try:
        import sentry_sdk
        from sentry_sdk.integrations.flask import FlaskIntegration

        sentry_sdk.init(dsn=dsn, integrations=[FlaskIntegration()], traces_sample_rate=0.05)
    except Exception:
        app.logger.exception("Sentry initialization failed")


def create_app():
    load_dotenv()

    app = Flask(__name__)

    secret_key = os.environ.get("SECRET_KEY", "").strip()
    app_env = os.environ.get("APP_ENV", os.environ.get("FLASK_ENV", "development")).strip().lower()
    is_prod = app_env == "production"
    if not secret_key:
        if not is_prod:
            secret_key = "dev-only-change-me"
        else:
            raise RuntimeError("SECRET_KEY is not set")

    app.config["SECRET_KEY"] = secret_key
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///skillsync.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    app.config["UPLOAD_FOLDER"] = os.environ.get("UPLOAD_FOLDER", os.path.join(app.instance_path, "private_uploads"))
    app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))
    app.config["CV_MAX_FILE_BYTES"] = int(os.environ.get("CV_MAX_FILE_BYTES", 2 * 1024 * 1024))
    app.config["CV_RETENTION_DAYS"] = int(os.environ.get("CV_RETENTION_DAYS", 180))
    app.config["PRIVATE_UPLOAD_DIR"] = os.environ.get(
        "PRIVATE_UPLOAD_DIR", os.path.join(app.instance_path, "private_chat_uploads")
    )
    app.config["CHAT_ALLOWED_EXTENSIONS"] = {
        x.strip().lower()
        for x in os.environ.get("CHAT_ALLOWED_EXTENSIONS", "png,jpg,jpeg,pdf,docx,zip,txt").split(",")
        if x.strip()
    }

    app.config["STORAGE_PROVIDER"] = os.environ.get("STORAGE_PROVIDER", "local").strip().lower()
    app.config["S3_BUCKET"] = os.environ.get("S3_BUCKET", "")
    app.config["S3_REGION"] = os.environ.get("S3_REGION", "us-east-1")
    app.config["LMSTUDIO_BASE_URL"] = os.environ.get("LMSTUDIO_BASE_URL", "http://localhost:1234").strip()
    app.config["LMSTUDIO_CHAT_ENDPOINT"] = os.environ.get("LMSTUDIO_CHAT_ENDPOINT", "/v1/chat/completions").strip()
    app.config["LMSTUDIO_MODEL"] = os.environ.get("LMSTUDIO_MODEL", "openai/gpt-oss-20b").strip()
    app.config["SMTP_HOST"] = os.environ.get("SMTP_HOST", "").strip()
    app.config["SMTP_PORT"] = int(os.environ.get("SMTP_PORT", "587"))
    app.config["SMTP_USERNAME"] = os.environ.get("SMTP_USERNAME", "").strip()
    app.config["SMTP_PASSWORD"] = os.environ.get("SMTP_PASSWORD", "").strip()
    app.config["SMTP_USE_TLS"] = os.environ.get("SMTP_USE_TLS", "1").strip().lower() in {"1", "true", "yes", "on"}
    app.config["MAIL_FROM"] = os.environ.get("MAIL_FROM", "").strip()
    app.config["MAIL_FROM_NAME"] = os.environ.get("MAIL_FROM_NAME", "SkillSync").strip()

    admin_path = os.environ.get("ADMIN_PATH", "_control-panel").strip().lstrip("/")
    app.config["ADMIN_PATH"] = admin_path
    app.config["ADMIN_PREFIX"] = os.environ.get("ADMIN_PREFIX", f"/{admin_path}")
    app.config["ADMIN_REQUIRE_KEY"] = _as_bool(os.environ.get("ADMIN_REQUIRE_KEY", "0"), False)
    app.config["ADMIN_KEY"] = os.environ.get("ADMIN_KEY", "").strip()
    app.config["ADMIN_ALLOWED_IPS"] = {
        x.strip() for x in os.environ.get("ADMIN_ALLOWED_IPS", "").split(",") if x.strip()
    }
    app.config["ADMIN_SESSION_TTL_SECONDS"] = int(os.environ.get("ADMIN_SESSION_TTL_SECONDS", "900"))

    app.config["PER_PAGE"] = int(os.environ.get("PER_PAGE", 10))
    app.config["PASSWORD_RESET_TTL_MINUTES"] = int(os.environ.get("PASSWORD_RESET_TTL_MINUTES", "30"))
    app.config["RATELIMIT_STORAGE_URI"] = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")
    app.config["ADMIN_PENDING_PROJECT_HOURS"] = int(os.environ.get("ADMIN_PENDING_PROJECT_HOURS", "24"))
    app.config["ADMIN_ENGAGEMENT_STALE_DAYS"] = int(os.environ.get("ADMIN_ENGAGEMENT_STALE_DAYS", "3"))
    app.config["ADMIN_SUBMITTED_WAIT_HOURS"] = int(os.environ.get("ADMIN_SUBMITTED_WAIT_HOURS", "48"))
    app.config["ADMIN_CERTREQ_PENDING_HOURS"] = int(os.environ.get("ADMIN_CERTREQ_PENDING_HOURS", "24"))
    app.config["ADMIN_CERT_APPROVED_MISSING_HOURS"] = int(
        os.environ.get("ADMIN_CERT_APPROVED_MISSING_HOURS", "1")
    )
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SECURE"] = is_prod
    app.config["SESSION_COOKIE_SAMESITE"] = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["PRIVATE_UPLOAD_DIR"], exist_ok=True)

    if _as_bool(os.environ.get("TRUST_PROXY", "0"), False):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    _configure_logging(app)
    _init_sentry(app)

    if app.config["ADMIN_REQUIRE_KEY"] and not app.config["ADMIN_KEY"]:
        if app_env != "development":
            raise RuntimeError("ADMIN_REQUIRE_KEY enabled but ADMIN_KEY is empty")
        app.logger.warning("ADMIN_REQUIRE_KEY enabled but ADMIN_KEY is empty")

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)

    @app.before_request
    def add_request_context_to_logs():
        app.logger.info(
            "request",
            extra={
                "request_id": request.headers.get("X-Request-ID", ""),
                "path": request.path,
            },
        )

    @app.before_request
    def block_banned_users():
        if current_user.is_authenticated and getattr(current_user, "is_banned", False):
            logout_user()
            flash("Your account has been suspended. Contact support.", "danger")
            return redirect(url_for("main.home"))

    @app.after_request
    def add_security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        if is_prod:
            resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return resp

    from .blueprints.main.routes import bp as main_bp
    from .blueprints.auth.routes import bp as auth_bp
    from .blueprints.student.routes import bp as student_bp
    from .blueprints.sme.routes import bp as sme_bp
    from .blueprints.admin.routes import bp as admin_bp
    from .blueprints.engagement.routes import bp as engagement_bp
    from .blueprints.helpbot.routes import bp as helpbot_bp
    from .cli import admin_run

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp, url_prefix="/student")
    app.register_blueprint(sme_bp, url_prefix="/sme")
    app.register_blueprint(engagement_bp, url_prefix="/engagements")
    app.register_blueprint(admin_bp, url_prefix=app.config["ADMIN_PREFIX"])
    app.register_blueprint(helpbot_bp, url_prefix="/api/help")
    app.cli.add_command(admin_run)

    @app.context_processor
    def inject_security_context():
        return {
            "admin_require_key": app.config["ADMIN_REQUIRE_KEY"],
        }

    @app.errorhandler(CSRFError)
    def handle_csrf_error(err):
        app.logger.warning("csrf_error", extra={"path": request.path, "message": err.description})
        flash("Security token invalid or expired. Please try again.", "danger")
        return redirect(request.referrer or url_for("main.home"))

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("errors/500.html"), 500

    with app.app_context():
        from . import models  # noqa: F401

    return app
