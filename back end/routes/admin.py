from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from mysql.connector import IntegrityError
from auth_utils import role_required
from database import db_cursor, log_audit
from validators import check_duplicate_or_reusable_certificate

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _generate_certificate_number(cur) -> str:
    """Generate unique certificate number in format BON-YYYY-XXXX."""
    year = date.today().year
    cur.execute(
        "SELECT COUNT(*) AS cnt FROM certificates WHERE YEAR(issue_date) = %s",
        (year,),
    )
    row = cur.fetchone()
    next_seq = (row["cnt"] if isinstance(row, dict) else row[0]) + 1
    return f"BON-{year}-{next_seq:04d}"


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    status_filter = (request.args.get("status") or "Pending Admin").strip()
    search = (request.args.get("q") or "").strip()

    query = """
        SELECT br.*,
               u_inc.full_name AS incharge_name,
               c.id AS certificate_id,
               c.certificate_number
        FROM bonafide_requests br
        LEFT JOIN users u_inc ON u_inc.id = br.incharge_id
        LEFT JOIN certificates c ON c.request_id = br.id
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
                SUM(CASE WHEN status = 'Pending Admin' THEN 1 ELSE 0 END) AS pending_admin,
                SUM(CASE WHEN status = 'Issued' THEN 1 ELSE 0 END) AS issued,
                SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected
            FROM bonafide_requests
            """
        )
        stats = cur.fetchone() or {}

    return render_template(
        "admin/dashboard.html",
        applications=applications,
        stats=stats,
        status_filter=status_filter,
        search=search,
    )


@admin_bp.route("/review/<int:req_id>", methods=["GET", "POST"])
@role_required("admin")
def review(req_id):
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """
            SELECT br.*,
                   sp.semester, sp.phone,
                   u.email AS student_email,
                   u_inc.full_name AS incharge_name,
                   c.id AS certificate_id,
                   c.certificate_number
            FROM bonafide_requests br
            JOIN users u ON u.id = br.student_user_id
            LEFT JOIN student_profiles sp ON sp.user_id = br.student_user_id
            LEFT JOIN users u_inc ON u_inc.id = br.incharge_id
            LEFT JOIN certificates c ON c.request_id = br.id
            WHERE br.id = %s
            LIMIT 1
            """,
            (req_id,),
        )
        app_req = cur.fetchone()

    if not app_req:
        flash("Application not found.", "danger")
        return redirect(url_for("admin.dashboard"))

    # Always check if a certificate already exists for this student + purpose + academic year
    duplicate_check = check_duplicate_or_reusable_certificate(
        app_req["register_number"],
        app_req["purpose"],
        app_req["academic_year"],
    )
    # Ignore "pending" block for the current request itself; only flag already-issued certificates
    existing_cert = (
        duplicate_check.get("certificate")
        if duplicate_check.get("reason") == "issued"
        else None
    )

    if request.method == "POST":
        if app_req["status"] != "Pending Admin":
            flash("Only applications with status 'Pending Admin' can be approved or rejected by Admin.", "warning")
            return redirect(url_for("admin.review", req_id=req_id))

        action = (request.form.get("action") or "").strip().lower()
        remarks = (request.form.get("remarks") or "").strip()
        admin_id = session["user_id"]

        if action == "approve":
            if existing_cert:
                flash(
                    "Certificate already issued for this purpose and academic year. "
                    f"(Existing Certificate: {existing_cert['certificate_number']})",
                    "danger",
                )
                return render_template(
                    "admin/review.html", app_req=app_req, existing_cert=existing_cert
                )

            try:
                with db_cursor(dictionary=True, commit=True) as cur:
                    cert_number = _generate_certificate_number(cur)
                    issue_dt = date.today()

                    cur.execute(
                        """
                        INSERT INTO certificates (
                            request_id, certificate_number, student_user_id,
                            student_name, register_number, department,
                            academic_year, purpose, purpose_normalized,
                            issue_date, issued_by_admin_id
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            req_id,
                            cert_number,
                            app_req["student_user_id"],
                            app_req["student_name"],
                            app_req["register_number"],
                            app_req["department"],
                            app_req["academic_year"],
                            app_req["purpose"],
                            app_req["purpose_normalized"],
                            issue_dt,
                            admin_id,
                        ),
                    )
                    cert_id = cur.lastrowid

                    cur.execute(
                        """
                        UPDATE bonafide_requests
                        SET status = 'Issued',
                            admin_id = %s,
                            admin_remarks = %s,
                            admin_reviewed_at = NOW()
                        WHERE id = %s AND status = 'Pending Admin'
                        """,
                        (admin_id, remarks or "Approved and certificate issued.", req_id),
                    )

                log_audit(
                    admin_id,
                    "admin",
                    "ISSUE_CERTIFICATE",
                    "certificate",
                    cert_id,
                    f"Issued certificate {cert_number} for request #{req_id}",
                    request.remote_addr,
                )
                flash(
                    f"Bonafide Certificate {cert_number} generated and issued successfully!",
                    "success",
                )
                return redirect(url_for("admin.view_certificate", cert_id=cert_id))

            except IntegrityError:
                flash(
                    "Certificate already issued for this purpose and academic year.",
                    "danger",
                )
                return redirect(url_for("admin.review", req_id=req_id))

        elif action == "reject":
            if not remarks or len(remarks) < 5:
                flash("Please enter clear rejection remarks (minimum 5 characters).", "danger")
                return render_template(
                    "admin/review.html", app_req=app_req, existing_cert=existing_cert
                )

            with db_cursor(dictionary=False, commit=True) as cur:
                cur.execute(
                    """
                    UPDATE bonafide_requests
                    SET status = 'Rejected',
                        admin_id = %s,
                        admin_remarks = %s,
                        admin_reviewed_at = NOW(),
                        rejection_remarks = %s,
                        rejected_by_role = 'admin'
                    WHERE id = %s AND status = 'Pending Admin'
                    """,
                    (admin_id, remarks, remarks, req_id),
                )
            log_audit(
                admin_id,
                "admin",
                "ADMIN_REJECT",
                "bonafide_request",
                req_id,
                f"Admin rejected request #{req_id}: {remarks}",
                request.remote_addr,
            )
            flash(f"Application #{req_id} has been rejected with remarks.", "info")
            return redirect(url_for("admin.dashboard"))

        else:
            flash("Invalid review action.", "danger")

    return render_template(
        "admin/review.html", app_req=app_req, existing_cert=existing_cert
    )


@admin_bp.route("/certificates")
@role_required("admin")
def certificates():
    search = (request.args.get("q") or "").strip()
    query = """
        SELECT c.*, u.full_name AS issued_by_name
        FROM certificates c
        LEFT JOIN users u ON u.id = c.issued_by_admin_id
        WHERE 1=1
    """
    params = []
    if search:
        query += " AND (c.certificate_number LIKE %s OR c.student_name LIKE %s OR c.register_number LIKE %s OR c.purpose LIKE %s)"
        like = f"%{search}%"
        params.extend([like, like, like, like])
    query += " ORDER BY c.created_at DESC"

    with db_cursor(dictionary=True) as cur:
        cur.execute(query, tuple(params))
        certs = cur.fetchall()

    return render_template("admin/certificates.html", certs=certs, search=search)


@admin_bp.route("/certificate/<int:cert_id>")
@role_required("admin")
def view_certificate(cert_id):
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """
            SELECT c.*, u.full_name AS issued_by_name
            FROM certificates c
            LEFT JOIN users u ON u.id = c.issued_by_admin_id
            WHERE c.id = %s
            LIMIT 1
            """,
            (cert_id,),
        )
        cert = cur.fetchone()

    if not cert:
        flash("Certificate not found.", "danger")
        return redirect(url_for("admin.certificates"))

    return render_template("certificates/view.html", cert=cert, back_url=url_for("admin.certificates"))


@admin_bp.route("/history")
@role_required("admin")
def history():
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """
            SELECT br.*,
                   u_inc.full_name AS incharge_name,
                   u_adm.full_name AS admin_name,
                   c.id AS certificate_id,
                   c.certificate_number
            FROM bonafide_requests br
            LEFT JOIN users u_inc ON u_inc.id = br.incharge_id
            LEFT JOIN users u_adm ON u_adm.id = br.admin_id
            LEFT JOIN certificates c ON c.request_id = br.id
            ORDER BY br.updated_at DESC
            """
        )
        history_rows = cur.fetchall()

    return render_template("admin/history.html", history_rows=history_rows)


@admin_bp.route("/reports")
@role_required("admin")
def reports():
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """
            SELECT
                COUNT(*) AS total_requests,
                SUM(CASE WHEN status = 'Pending Incharge' THEN 1 ELSE 0 END) AS pending_incharge,
                SUM(CASE WHEN status = 'Pending Admin' THEN 1 ELSE 0 END) AS pending_admin,
                SUM(CASE WHEN status = 'Issued' THEN 1 ELSE 0 END) AS issued,
                SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected
            FROM bonafide_requests
            """
        )
        summary = cur.fetchone() or {}

        cur.execute(
            """
            SELECT department, COUNT(*) AS total,
                   SUM(CASE WHEN status = 'Issued' THEN 1 ELSE 0 END) AS issued_count,
                   SUM(CASE WHEN status = 'Rejected' THEN 1 ELSE 0 END) AS rejected_count
            FROM bonafide_requests
            GROUP BY department
            ORDER BY total DESC
            """
        )
        by_department = cur.fetchall()

        cur.execute(
            """
            SELECT purpose, COUNT(*) AS total
            FROM bonafide_requests
            GROUP BY purpose
            ORDER BY total DESC
            """
        )
        by_purpose = cur.fetchall()

        cur.execute(
            """
            SELECT al.*, u.username
            FROM audit_logs al
            LEFT JOIN users u ON u.id = al.user_id
            ORDER BY al.created_at DESC
            LIMIT 25
            """
        )
        recent_logs = cur.fetchall()

    return render_template(
        "admin/reports.html",
        summary=summary,
        by_department=by_department,
        by_purpose=by_purpose,
        recent_logs=recent_logs,
    )
