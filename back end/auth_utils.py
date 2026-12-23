from functools import wraps
from flask import session, redirect, url_for, flash


def login_required(view_func):
    """Ensure user is authenticated before accessing a route."""
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)

    return wrapper


def role_required(*allowed_roles):
    """Ensure authenticated user has one of the permitted roles."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to continue.", "warning")
                return redirect(url_for("auth.login"))
            user_role = session.get("role")
            if user_role not in allowed_roles:
                flash("Access denied: you do not have permission to view that page.", "danger")
                return redirect(url_for("auth.dashboard_redirect"))
            return view_func(*args, **kwargs)

        return wrapper

    return decorator
