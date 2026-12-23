import re
from database import db_cursor

VALID_DEPARTMENTS = [
    "Computer Science and Engineering",
    "Information Technology",
    "Electronics and Communication Engineering",
    "Electrical and Electronics Engineering",
    "Mechanical Engineering",
    "Civil Engineering",
    "Artificial Intelligence and Data Science",
    "Master of Computer Applications",
]

VALID_PURPOSES = [
    "Bank Loan",
    "Scholarship Application",
    "Passport / Visa",
    "Bus / Train Pass",
    "Internship / Industrial Training",
    "Hostel Accommodation",
    "Fee Reimbursement",
    "Other",
]

REGISTER_NO_PATTERN = re.compile(r"^[A-Z0-9]{6,20}$")
ACADEMIC_YEAR_PATTERN = re.compile(r"^(\d{4})-(\d{4})$")
NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z\s\.]{1,118}$")


def normalize_purpose(purpose: str) -> str:
    """Normalize purpose text for consistent duplicate detection."""
    return re.sub(r"\s+", " ", (purpose or "").strip().lower())


def validate_bonafide_application(form_data: dict, student_profile: dict | None = None) -> list[str]:
    """
    Rule-based Intelligent Error Detection for Bonafide Certificate applications.
    Returns a list of clear, human-readable error messages. An empty list means valid.
    """
    errors = []

    student_name = (form_data.get("student_name") or "").strip()
    register_number = (form_data.get("register_number") or "").strip().upper()
    department = (form_data.get("department") or "").strip()
    academic_year = (form_data.get("academic_year") or "").strip()
    purpose = (form_data.get("purpose") or "").strip()
    custom_purpose = (form_data.get("custom_purpose") or "").strip()
    letter_details = (form_data.get("letter_details") or "").strip()

    effective_purpose = custom_purpose if purpose == "Other" and custom_purpose else purpose

    # 1. Empty required fields
    if not student_name:
        errors.append("Student Name is required.")
    if not register_number:
        errors.append("Register Number is required.")
    if not department:
        errors.append("Department is required.")
    if not academic_year:
        errors.append("Academic Year is required.")
    if not purpose:
        errors.append("Certificate Purpose is required.")
    elif purpose == "Other" and not custom_purpose:
        errors.append("Please specify your custom certificate purpose.")
    if not letter_details:
        errors.append("Required Letter Details cannot be empty.")

    # 2. Student name sanity check
    if student_name and not NAME_PATTERN.match(student_name):
        errors.append(
            "Student Name must contain only letters, spaces, or dots (minimum 2 characters)."
        )

    # 3. Invalid register number format (must be 6-20 alphanumeric chars with both letters & digits)
    if register_number:
        if not REGISTER_NO_PATTERN.match(register_number):
            errors.append(
                "Invalid Register Number format. Use 6 to 20 uppercase letters and numbers with no spaces (e.g., 22CS101)."
            )
        elif not (any(c.isalpha() for c in register_number) and any(c.isdigit() for c in register_number)):
            errors.append(
                "Register Number must include both letters and digits (e.g., 22CS101)."
            )

    # 4. Missing or inconsistent student profile details
    if student_profile:
        profile_reg = (student_profile.get("register_number") or "").strip().upper()
        profile_dept = (student_profile.get("department") or "").strip()
        if profile_reg and register_number and register_number != profile_reg:
            errors.append(
                f"Register Number mismatch: your student profile is registered as '{profile_reg}'."
            )
        if profile_dept and department and department != profile_dept:
            errors.append(
                f"Department mismatch: your student profile belongs to '{profile_dept}'."
            )
    else:
        errors.append(
            "Student profile details are missing. Please contact the Admin to complete your student profile."
        )

    # 5. Invalid academic year (YYYY-YYYY, consecutive years)
    if academic_year:
        match = ACADEMIC_YEAR_PATTERN.match(academic_year)
        if not match:
            errors.append(
                "Invalid Academic Year format. Use YYYY-YYYY (for example, 2025-2026)."
            )
        else:
            start_yr, end_yr = int(match.group(1)), int(match.group(2))
            if end_yr != start_yr + 1 or start_yr < 2000 or start_yr > 2035:
                errors.append(
                    "Invalid Academic Year range. End year must be exactly one year after start year (e.g., 2025-2026)."
                )

    # 6. Invalid or incomplete purpose & letter details
    if effective_purpose:
        if len(effective_purpose) < 4:
            errors.append("Certificate Purpose is too short (minimum 4 characters).")
        elif effective_purpose.isdigit():
            errors.append("Certificate Purpose cannot be only numbers.")
        elif len(set(effective_purpose.lower().replace(" ", ""))) <= 2:
            errors.append("Please enter a valid, meaningful Certificate Purpose.")

    if letter_details:
        if len(letter_details) < 15:
            errors.append(
                "Required Letter Details are incomplete. Please provide at least 15 characters explaining why you need the certificate."
            )
        elif effective_purpose and normalize_purpose(letter_details) == normalize_purpose(effective_purpose):
            errors.append(
                "Required Letter Details should explain the context (e.g., bank name, scholarship scheme, or authority) rather than repeating only the purpose."
            )

    return errors


def check_duplicate_or_reusable_certificate(register_number: str, purpose: str, academic_year: str) -> dict:
    """
    Check if a certificate has already been issued or an active request is pending
    for the same (register_number, purpose, academic_year).
    Rejected applications do NOT block re-application.
    """
    reg = (register_number or "").strip().upper()
    norm_purpose = normalize_purpose(purpose)
    acad_year = (academic_year or "").strip()

    with db_cursor(dictionary=True) as cur:
        # 1. Check issued certificates table
        cur.execute(
            """
            SELECT id, certificate_number, issue_date, purpose
            FROM certificates
            WHERE register_number = %s
              AND purpose_normalized = %s
              AND academic_year = %s
            LIMIT 1
            """,
            (reg, norm_purpose, acad_year),
        )
        existing_cert = cur.fetchone()
        if existing_cert:
            return {
                "blocked": True,
                "reason": "issued",
                "message": "Certificate already issued for this purpose and academic year.",
                "certificate": existing_cert,
            }

        # 2. Check active (non-rejected) requests
        cur.execute(
            """
            SELECT id, status, created_at
            FROM bonafide_requests
            WHERE register_number = %s
              AND purpose_normalized = %s
              AND academic_year = %s
              AND status IN ('Pending Incharge', 'Pending Admin')
            LIMIT 1
            """,
            (reg, norm_purpose, acad_year),
        )
        active_req = cur.fetchone()
        if active_req:
            return {
                "blocked": True,
                "reason": "pending",
                "message": (
                    f"An active application (#{active_req['id']}) for this purpose and "
                    f"academic year is already '{active_req['status']}'."
                ),
                "request": active_req,
            }

    return {"blocked": False, "reason": None, "message": None}
