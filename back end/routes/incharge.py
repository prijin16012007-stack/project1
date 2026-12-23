from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from auth_utils import role_required
from database import db_cursor, log_audit

incharge_bp = Blueprint("incharge", __name__, url_prefix="/incharge")


@incharge_bp.route("/dashboard")
@role_required("incharge")
def dashboard():
    status_filter = (request.args.get("status") or "Pending Incharge").strip()
    search = (request.args.get("q") or "").strip()

    query = """
        SELECT br.*, sp.semester, sp.phone
        FROM bonafide_requests br
        LEFT JOIN student_profiles sp ON sp.user_id = br.student_user_id
        WHERE 1=1
    """
    params = []

    if status_filter and status_filter != "All":
        query += " AND br.status = %s"
        params.append(status_filter)

    if search:
        query += " AND (br.student_name LIKE %s OR br.register_number LIKE %s OR br.purpose LIKE %s)"
        like = f"%{search}%"
        params.extend([like, like, like])

    query += " ORDER BY br.created_at DESC"

    with db_cursor(dictionary=True) as cur:
        cur.execute(query, tuple(params))
        applications = cur.fetchall()

        cur.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'Pending Incharge' THEN 1 ELSE 0 END) AS pending_incharge,
                SUM(CASE WHEN status = 'Pending Admin' THEN 1 ELSE 0 END) AS forwarded,
                SUM(CASE WHEN status = 'Issued' THEN 1 ELSE 0 END) AS issued,
                SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected
            FROM bonafide_requests
            """
        )
        stats = cur.fetchone() or {}

    return render_template(
        "incharge/dashboard.html",
        applications=applications,
        stats=stats,
        status_filter=status_filter,
        search=search,
    )


@incharge_bp.route("/review/<int:req_id>", methods=["GET", "POST"])
@role_required("incharge")
def review(req_id):
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """
            SELECT br.*, sp.semester, sp.phone, u.email AS student_email
            FROM bonafide_requests br
            JOIN users u ON u.id = br.student_user_id
            LEFT JOIN student_profiles sp ON sp.user_id = br.student_user_id
            WHERE br.id = %s
            LIMIT 1
            """,
            (req_id,),
        )
        app_req = cur.fetchone()

    if not app_req:
        flash("Application not found.", "danger")
        return redirect(url_for("incharge.dashboard"))

    if request.method == "POST":
        if app_req["status"] != "Pending Incharge":
            flash("This application has already been processed by Class Incharge.", "warning")
            return redirect(url_for("incharge.review", req_id=req_id))

        action = (request.form.get("action") or "").strip().lower()
        remarks = (request.form.get("remarks") or "").strip()
        incharge_id = session["user_id"]

        if action == "approve":
            with db_cursor(dictionary=False, commit=True) as cur:
                cur.execute(
                    """
                    UPDATE bonafide_requests
                    SET status = 'Pending Admin',
                        incharge_id = %s,
                        incharge_remarks = %s,
                        incharge_reviewed_at = NOW()
                    WHERE id = %s AND status = 'Pending Incharge'
                    """,
                    (incharge_id, remarks or "Verified and forwarded to Admin.", req_id),
                )
            log_audit(
                incharge_id,
                "incharge",
                "INCHARGE_APPROVE",
                "bonafide_request",
                req_id,
                f"Approved request #{req_id} and forwarded to Admin",
                request.remote_addr,
            )
            flash(
                f"Application #{req_id} approved and forwarded to Admin (Status: Pending Admin).",
                "success",
            )
            return redirect(url_for("incharge.dashboard"))

        elif action == "reject":
            if not remarks or len(remarks) < 5:
                flash("Please enter clear rejection remarks (minimum 5 characters).", "danger")
                return render_template("incharge/review.html", app_req=app_req)

            with db_cursor(dictionary=False, commit=True) as cur:
                cur.execute(
                    """
                    UPDATE bonafide_requests
                    SET status = 'Rejected',
                        incharge_id = %s,
                        incharge_remarks = %s,
                        incharge_reviewed_at = NOW(),
                        rejection_remarks = %s,
                        rejected_by_role = 'incharge'
                    WHERE id = %s AND status = 'Pending Incharge'
                    """,
                    (incharge_id, remarks, remarks, req_id),
                )
            log_audit(
                incharge_id,
                "incharge",
                "INCHARGE_REJECT",
                "bonafide_request",
                req_id,
                f"Rejected request #{req_id}: {remarks}",
                request.remote_addr,
            )
            flash(f"Application #{req_id} has been rejected with remarks.", "info")
            return redirect(url_for("incharge.dashboard"))

        else:
            flash("Invalid review action.", "danger")

    return render_template("incharge/review.html", app_req=app_req)
