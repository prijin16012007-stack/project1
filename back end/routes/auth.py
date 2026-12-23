from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
from database import db_cursor, log_audit

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("auth.dashboard_redirect"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/dashboard")
def dashboard_redirect():
    role = session.get("role")
    if role == "student":
        return redirect(url_for("student.dashboard"))
    if role == "incharge":
        return redirect(url_for("incharge.dashboard"))
    if role == "admin":
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("auth.dashboard_redirect"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        selected_role = (request.form.get("role") or "").strip().lower()

        if not username or not password:
            flash("Please enter both username and password.", "danger")
            return render_template("auth/login.html", selected_role=selected_role)

        with db_cursor(dictionary=True) as cur:
            cur.execute(
                """
                SELECT id, username, email, password_hash, full_name, role, department, is_active
                FROM users
                WHERE username = %s
                LIMIT 1
                """,
                (username,),
            )
            user = cur.fetchone()

        if not user or not check_password_hash(user["password_hash"], password):
            log_audit(
                None,
                selected_role or "unknown",
                "LOGIN_FAILED",
                "user",
                None,
                f"Failed login attempt for username '{username}'",
                request.remote_addr,
            )
            flash("Invalid username or password.", "danger")
            return render_template("auth/login.html", selected_role=selected_role)

        if not user["is_active"]:
            flash("Your account is deactivated. Please contact the Administrator.", "danger")
            return render_template("auth/login.html", selected_role=selected_role)

        if selected_role and user["role"] != selected_role:
            flash(
                f"Role mismatch: this account is registered as '{user['role'].title()}', not '{selected_role.title()}'.",
                "warning",
            )
            return render_template("auth/login.html", selected_role=selected_role)

        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["full_name"] = user["full_name"]
        session["role"] = user["role"]
        session["department"] = user["department"]

        log_audit(
            user["id"],
            user["role"],
            "LOGIN_SUCCESS",
            "user",
            user["id"],
            f"User '{user['username']}' logged in as {user['role']}",
            request.remote_addr,
        )

        flash(f"Welcome back, {user['full_name']}!", "success")
        return redirect(url_for("auth.dashboard_redirect"))

    return render_template("auth/login.html", selected_role="student")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    user_id = session.get("user_id")
    role = session.get("role")
    username = session.get("username")
    if user_id:
        log_audit(
            user_id,
            role,
            "LOGOUT",
            "user",
            user_id,
            f"User '{username}' logged out",
            request.remote_addr,
        )
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("auth.login"))
