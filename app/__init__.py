import json
import logging
import os

from dotenv import load_dotenv
from flask import Flask, render_template, request

from .extensions import db, limiter, login_manager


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
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///skillsync.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    app.config["UPLOAD_FOLDER"] = os.environ.get("UPLOAD_FOLDER", os.path.join(app.instance_path, "private_uploads"))
    app.config["MAX_CONTENT_LENGTH"] = int(os.environ.get("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))
    app.config["CV_MAX_FILE_BYTES"] = int(os.environ.get("CV_MAX_FILE_BYTES", 2 * 1024 * 1024))
    app.config["CV_RETENTION_DAYS"] = int(os.environ.get("CV_RETENTION_DAYS", 180))

    app.config["STORAGE_PROVIDER"] = os.environ.get("STORAGE_PROVIDER", "local").strip().lower()
    app.config["S3_BUCKET"] = os.environ.get("S3_BUCKET", "")
    app.config["S3_REGION"] = os.environ.get("S3_REGION", "us-east-1")

    app.config["ADMIN_PREFIX"] = os.environ.get("ADMIN_PREFIX", "/_control-panel-9f3a")
    app.config["ADMIN_REQUIRE_KEY"] = _as_bool(os.environ.get("ADMIN_REQUIRE_KEY", "1"), True)
    app.config["ADMIN_ALLOWED_IPS"] = {
        x.strip() for x in os.environ.get("ADMIN_ALLOWED_IPS", "").split(",") if x.strip()
    }

    app.config["PER_PAGE"] = int(os.environ.get("PER_PAGE", 10))
    app.config["RATELIMIT_STORAGE_URI"] = os.environ.get("RATELIMIT_STORAGE_URI", "memory://")

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    _configure_logging(app)
    _init_sentry(app)

    db.init_app(app)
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

    from .blueprints.main.routes import bp as main_bp
    from .blueprints.auth.routes import bp as auth_bp
    from .blueprints.student.routes import bp as student_bp
    from .blueprints.sme.routes import bp as sme_bp
    from .blueprints.admin.routes import bp as admin_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp, url_prefix="/student")
    app.register_blueprint(sme_bp, url_prefix="/sme")
    app.register_blueprint(admin_bp, url_prefix=app.config["ADMIN_PREFIX"])

    @app.context_processor
    def inject_security_context():
        return {
            "admin_require_key": app.config["ADMIN_REQUIRE_KEY"],
        }

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("errors/500.html"), 500

    with app.app_context():
        from . import models  # noqa: F401

        db.create_all()

    return app
