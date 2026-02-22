import os

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ...decorators import role_required
from ...extensions import db
from ...models import Project, User

bp = Blueprint("admin", __name__, template_folder="templates")


def _admin_key_valid() -> bool:
    key = os.environ.get("ADMIN_KEY", "").strip()
    if not key:
        return False
    provided = request.args.get("k") or request.headers.get("X-ADMIN-KEY")
    return provided == key


@bp.before_request
def admin_gate():
    # Primary security: authenticated admin role.
    # Optional defense-in-depth: key gate and IP allowlist.
    allowed_ips = current_app.config.get("ADMIN_ALLOWED_IPS", set())
    if allowed_ips and request.remote_addr not in allowed_ips:
        abort(404)

    require_key = current_app.config.get("ADMIN_REQUIRE_KEY", True)

    if current_user.is_authenticated and current_user.role == "admin":
        if require_key and not _admin_key_valid():
            abort(404)
        return

    # Keep route undiscoverable for non-admins unless the key is provided.
    if not _admin_key_valid():
        abort(404)


@bp.get("/dashboard")
@login_required
@role_required("admin")
def dashboard():
    user_count = User.query.count()
    project_count = Project.query.count()
    open_count = Project.query.filter_by(status="open").count()
    return render_template("admin/dashboard.html", user_count=user_count, project_count=project_count, open_count=open_count)


@bp.get("/users")
@login_required
@role_required("admin")
def users():
    q = request.args.get("q", "").strip().lower()
    page = request.args.get("page", default=1, type=int)

    query = User.query
    if q:
        query = query.filter(User.email.ilike(f"%{q}%") | User.name.ilike(f"%{q}%"))

    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page,
        per_page=current_app.config.get("PER_PAGE", 10),
        error_out=False,
    )
    return render_template("admin/users.html", users=pagination.items, q=q, pagination=pagination)


@bp.post("/users/<int:user_id>/toggle-active")
@login_required
@role_required("admin")
def toggle_active(user_id: int):
    if user_id == current_user.id:
        flash("You cannot deactivate your own account.", "warning")
        return redirect(url_for("admin.users", k=request.args.get("k")))

    user = User.query.get_or_404(user_id)
    user.is_active = not user.is_active
    db.session.commit()
    flash("User status updated.", "success")
    return redirect(url_for("admin.users", k=request.args.get("k")))


@bp.post("/users/<int:user_id>/promote")
@login_required
@role_required("admin")
def promote(user_id: int):
    user = User.query.get_or_404(user_id)
    if user.role == "admin":
        flash("User is already an admin.", "info")
        return redirect(url_for("admin.users", k=request.args.get("k")))
    user.role = "admin"
    db.session.commit()
    flash("User promoted to admin.", "success")
    return redirect(url_for("admin.users", k=request.args.get("k")))


@bp.get("/projects")
@login_required
@role_required("admin")
def projects():
    page = request.args.get("page", default=1, type=int)
    pagination = Project.query.order_by(Project.created_at.desc()).paginate(
        page=page,
        per_page=current_app.config.get("PER_PAGE", 10),
        error_out=False,
    )
    return render_template("admin/projects.html", projects=pagination.items, pagination=pagination)


@bp.post("/projects/<int:project_id>/close")
@login_required
@role_required("admin")
def close_project(project_id: int):
    project = Project.query.get_or_404(project_id)
    project.status = "closed"
    db.session.commit()
    flash("Project closed.", "success")
    return redirect(url_for("admin.projects", k=request.args.get("k")))
