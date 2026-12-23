from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from auth_utils import role_required
from database import db_cursor, log_audit
from validators import (
    VALID_DEPARTMENTS,
    VALID_PURPOSES,
    normalize_purpose,
    validate_bonafide_application,
    check_duplicate_or_reusable_certificate,
)

student_bp = Blueprint("student", __name__, url_prefix="/student")


def _get_student_profile(user_id: int):
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """
            SELECT sp.*, u.full_name, u.email
            FROM student_profiles sp
            JOIN users u ON u.id = sp.user_id
            WHERE sp.user_id = %s
            LIMIT 1
            """,
            (user_id,),
        )
        return cur.fetchone()


@student_bp.route("/dashboard")
@role_required("student")
def dashboard():
    user_id = session["user_id"]
    profile = _get_student_profile(user_id)

    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """
            SELECT br.*,
                   c.id AS certificate_id,
                   c.certificate_number,
                   c.issue_date
            FROM bonafide_requests br
            LEFT JOIN certificates c ON c.request_id = br.id
            WHERE br.student_user_id = %s
            ORDER BY br.created_at DESC
            """,
            (user_id,),
        )
        requests_list = cur.fetchall()

    stats = {
        "total": len(requests_list),
        "pending_incharge": sum(1 for r in requests_list if r["status"] == "Pending Incharge"),
        "pending_admin": sum(1 for r in requests_list if r["status"] == "Pending Admin"),
        "issued": sum(1 for r in requests_list if r["status"] == "Issued"),
        "rejected": sum(1 for r in requests_list if r["status"] == "Rejected"),
    }

    return render_template(
        "student/dashboard.html",
        profile=profile,
        requests_list=requests_list,
        stats=stats,
    )


@student_bp.route("/apply", methods=["GET", "POST"])
@role_required("student")
def apply():
    user_id = session["user_id"]
    profile = _get_student_profile(user_id)

    form_values = {
        "student_name": (profile or {}).get("full_name", session.get("full_name", "")),
        "register_number": (profile or {}).get("register_number", ""),
        "department": (profile or {}).get("department", session.get("department", "")),
        "academic_year": (profile or {}).get("academic_year", "2025-2026"),
        "purpose": "",
        "custom_purpose": "",
        "letter_details": "",
    }

    if request.method == "POST":
        form_values = {
            "student_name": (request.form.get("student_name") or "").strip(),
            "register_number": (request.form.get("register_number") or "").strip().upper(),
            "department": (request.form.get("department") or "").strip(),
            "academic_year": (request.form.get("academic_year") or "").strip(),
            "purpose": (request.form.get("purpose") or "").strip(),
            "custom_purpose": (request.form.get("custom_purpose") or "").strip(),
            "letter_details": (request.form.get("letter_details") or "").strip(),
        }

        effective_purpose = (
            form_values["custom_purpose"]
            if form_values["purpose"] == "Other" and form_values["custom_purpose"]
            else form_values["purpose"]
        )

        # Intelligent Error Detection (Server-Side)
        errors = validate_bonafide_application(form_values, profile)

        duplicate_info = None
        if not errors:
            duplicate_info = check_duplicate_or_reusable_certificate(
                form_values["register_number"],
                effective_purpose,
                form_values["academic_year"],
            )
            if duplicate_info["blocked"]:
                errors.append(duplicate_info["message"])

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "student/apply.html",
                profile=profile,
                form_values=form_values,
                departments=VALID_DEPARTMENTS,
                purposes=VALID_PURPOSES,
                duplicate_info=duplicate_info,
            )

        norm_purpose = normalize_purpose(effective_purpose)

        with db_cursor(dictionary=False, commit=True) as cur:
            cur.execute(
                """
                INSERT INTO bonafide_requests (
                    student_user_id, student_name, register_number, department,
                    academic_year, purpose, purpose_normalized, letter_details, status
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Pending Incharge')
                """,
                (
                    user_id,
                    form_values["student_name"],
                    form_values["register_number"],
                    form_values["department"],
                    form_values["academic_year"],
                    effective_purpose,
                    norm_purpose,
                    form_values["letter_details"],
                ),
            )
            new_req_id = cur.lastrowid

        log_audit(
            user_id,
            "student",
            "SUBMIT_APPLICATION",
            "bonafide_request",
            new_req_id,
            f"Submitted request #{new_req_id} for '{effective_purpose}' ({form_values['academic_year']})",
            request.remote_addr,
        )

        flash(
            f"Application #{new_req_id} submitted successfully! Current status: Pending Incharge.",
            "success",
        )
        return redirect(url_for("student.dashboard"))

    return render_template(
        "student/apply.html",
        profile=profile,
        form_values=form_values,
        departments=VALID_DEPARTMENTS,
        purposes=VALID_PURPOSES,
        duplicate_info=None,
    )


@student_bp.route("/api/check-duplicate", methods=["GET"])
@role_required("student")
def api_check_duplicate():
    register_number = (request.args.get("register_number") or "").strip().upper()
    purpose = (request.args.get("purpose") or "").strip()
    academic_year = (request.args.get("academic_year") or "").strip()

    if not register_number or not purpose or not academic_year:
        return jsonify({"blocked": False})

    result = check_duplicate_or_reusable_certificate(register_number, purpose, academic_year)
    if result.get("certificate") and result["certificate"].get("issue_date"):
        result["certificate"]["issue_date"] = str(result["certificate"]["issue_date"])
    if result.get("request") and result["request"].get("created_at"):
        result["request"]["created_at"] = str(result["request"]["created_at"])
    return jsonify(result)


@student_bp.route("/certificate/<int:cert_id>")
@role_required("student")
def view_certificate(cert_id):
    user_id = session["user_id"]
    with db_cursor(dictionary=True) as cur:
        cur.execute(
            """
            SELECT c.*, u.full_name AS issued_by_name
            FROM certificates c
            LEFT JOIN users u ON u.id = c.issued_by_admin_id
            WHERE c.id = %s AND c.student_user_id = %s
            LIMIT 1
            """,
            (cert_id, user_id),
        )
        cert = cur.fetchone()

    if not cert:
        flash("Certificate not found or you do not have permission to view it.", "danger")
        return redirect(url_for("student.dashboard"))

    return render_template("certificates/view.html", cert=cert, back_url=url_for("student.dashboard"))
