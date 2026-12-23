import os
import sys
import pytest

# Add backend root to sys.path
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app import create_app
from config import TestConfig
from database import db_cursor, check_db_connection
from seed import seed_demo_data


@pytest.fixture(scope="module")
def app():
    application = create_app(TestConfig)
    with application.app_context():
        seed_demo_data()
    yield application


@pytest.fixture(autouse=True)
def clean_requests_and_certs(app):
    """Reset bonafide_requests and certificates before each test for isolation."""
    with app.app_context():
        with db_cursor(dictionary=False, commit=True) as cur:
            cur.execute("DELETE FROM certificates")
            cur.execute("DELETE FROM bonafide_requests")


def login_as(client, username, password, role):
    return client.post(
        "/login",
        data={"username": username, "password": password, "role": role},
        follow_redirects=True,
    )


def test_12_database_connection(app):
    with app.app_context():
        ok, msg = check_db_connection()
        assert ok is True, msg
    client = app.test_client()
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"


def test_01_02_03_role_logins(app):
    client = app.test_client()

    # Student login
    res = login_as(client, "student1", "Student@123", "student")
    assert b"Student Dashboard" in res.data
    client.post("/logout", follow_redirects=True)

    # Class Incharge login
    res = login_as(client, "incharge1", "Incharge@123", "incharge")
    assert b"Class Incharge Dashboard" in res.data
    client.post("/logout", follow_redirects=True)

    # Admin login
    res = login_as(client, "admin1", "Admin@123", "admin")
    assert b"Admin Dashboard" in res.data
    client.post("/logout", follow_redirects=True)

    # Wrong password
    res = login_as(client, "student1", "WrongPass", "student")
    assert b"Invalid username or password" in res.data


def test_11_role_based_access_restrictions(app):
    client = app.test_client()

    # Unauthenticated redirect
    res = client.get("/student/dashboard", follow_redirects=True)
    assert b"Please log in to continue" in res.data

    # Student cannot access incharge or admin routes
    login_as(client, "student1", "Student@123", "student")
    res_inc = client.get("/incharge/dashboard", follow_redirects=True)
    assert b"Access denied" in res_inc.data
    res_adm = client.get("/admin/dashboard", follow_redirects=True)
    assert b"Access denied" in res_adm.data
    client.post("/logout", follow_redirects=True)

    # Incharge cannot access admin or student routes
    login_as(client, "incharge1", "Incharge@123", "incharge")
    res_adm = client.get("/admin/dashboard", follow_redirects=True)
    assert b"Access denied" in res_adm.data
    res_stu = client.get("/student/apply", follow_redirects=True)
    assert b"Access denied" in res_stu.data


def test_05_intelligent_error_detection_validation(app):
    client = app.test_client()
    login_as(client, "student1", "Student@123", "student")

    # Submit invalid register number, invalid academic year, short letter details
    res = client.post(
        "/student/apply",
        data={
            "student_name": "Aarav Sharma",
            "register_number": "123",
            "department": "Computer Science and Engineering",
            "academic_year": "2025-2029",
            "purpose": "Bank Loan",
            "letter_details": "short",
        },
        follow_redirects=True,
    )
    assert b"Invalid Register Number format" in res.data
    assert b"Invalid Academic Year range" in res.data
    assert b"Required Letter Details are incomplete" in res.data


def test_04_06_07_08_10_full_approval_workflow_and_certificate_generation(app):
    client = app.test_client()

    # Step 1 & 2: Student submits application -> Pending Incharge
    login_as(client, "student1", "Student@123", "student")
    res = client.post(
        "/student/apply",
        data={
            "student_name": "Aarav Sharma",
            "register_number": "22CS101",
            "department": "Computer Science and Engineering",
            "academic_year": "2025-2026",
            "purpose": "Bank Loan",
            "letter_details": "Required for State Bank of India education loan processing.",
        },
        follow_redirects=True,
    )
    assert b"Pending Incharge" in res.data

    with app.app_context():
        with db_cursor(dictionary=True) as cur:
            cur.execute("SELECT id, status FROM bonafide_requests ORDER BY id DESC LIMIT 1")
            req_row = cur.fetchone()
            assert req_row["status"] == "Pending Incharge"
            req_id = req_row["id"]
    client.post("/logout", follow_redirects=True)

    # Step 3 & 4: Class Incharge approves -> Pending Admin
    login_as(client, "incharge1", "Incharge@123", "incharge")
    res = client.post(
        f"/incharge/review/{req_id}",
        data={"action": "approve", "remarks": "Student verified in department."},
        follow_redirects=True,
    )
    assert b"Pending Admin" in res.data
    client.post("/logout", follow_redirects=True)

    # Step 5 & 6: Admin approves -> Issued + Certificate Generated
    login_as(client, "admin1", "Admin@123", "admin")
    res = client.post(
        f"/admin/review/{req_id}",
        data={"action": "approve", "remarks": "Approved for issue."},
        follow_redirects=True,
    )
    assert b"Bonafide Certificate" in res.data
    assert b"BON-" in res.data
    assert b"22CS101" in res.data
    client.post("/logout", follow_redirects=True)

    # Step 10: Student tracks status -> Issued & can view certificate
    login_as(client, "student1", "Student@123", "student")
    res = client.get("/student/dashboard")
    assert b"Issued" in res.data
    assert b"View / Print" in res.data


def test_09_duplicate_certificate_detection_and_reapply_after_rejection(app):
    client = app.test_client()

    # 1. Submit and reject first application -> Student CAN re-apply
    login_as(client, "student1", "Student@123", "student")
    client.post(
        "/student/apply",
        data={
            "student_name": "Aarav Sharma",
            "register_number": "22CS101",
            "department": "Computer Science and Engineering",
            "academic_year": "2025-2026",
            "purpose": "Scholarship Application",
            "letter_details": "Need certificate for State Merit Scholarship renewal.",
        },
        follow_redirects=True,
    )
    with app.app_context():
        with db_cursor(dictionary=True) as cur:
            cur.execute("SELECT id FROM bonafide_requests ORDER BY id DESC LIMIT 1")
            rejected_id = cur.fetchone()["id"]
    client.post("/logout", follow_redirects=True)

    # Incharge rejects with remarks
    login_as(client, "incharge1", "Incharge@123", "incharge")
    res = client.post(
        f"/incharge/review/{rejected_id}",
        data={"action": "reject", "remarks": "Please mention exact scholarship portal name."},
        follow_redirects=True,
    )
    assert b"rejected with remarks" in res.data
    client.post("/logout", follow_redirects=True)

    # Student sees rejection remarks and re-applies for same purpose & academic year
    login_as(client, "student1", "Student@123", "student")
    dash = client.get("/student/dashboard")
    assert b"Please mention exact scholarship portal name." in dash.data

    res_reapply = client.post(
        "/student/apply",
        data={
            "student_name": "Aarav Sharma",
            "register_number": "22CS101",
            "department": "Computer Science and Engineering",
            "academic_year": "2025-2026",
            "purpose": "Scholarship Application",
            "letter_details": "Required for National Scholarship Portal (NSP) 2025-26 verification.",
        },
        follow_redirects=True,
    )
    assert b"submitted successfully" in res_reapply.data
    with app.app_context():
        with db_cursor(dictionary=True) as cur:
            cur.execute("SELECT id FROM bonafide_requests ORDER BY id DESC LIMIT 1")
            second_id = cur.fetchone()["id"]
    client.post("/logout", follow_redirects=True)

    # Approve through Incharge and Admin
    login_as(client, "incharge1", "Incharge@123", "incharge")
    client.post(f"/incharge/review/{second_id}", data={"action": "approve"}, follow_redirects=True)
    client.post("/logout", follow_redirects=True)

    login_as(client, "admin1", "Admin@123", "admin")
    client.post(f"/admin/review/{second_id}", data={"action": "approve"}, follow_redirects=True)
    client.post("/logout", follow_redirects=True)

    # 2. Now try applying again for the SAME purpose & academic year -> MUST BE BLOCKED!
    login_as(client, "student1", "Student@123", "student")
    res_dup = client.post(
        "/student/apply",
        data={
            "student_name": "Aarav Sharma",
            "register_number": "22CS101",
            "department": "Computer Science and Engineering",
            "academic_year": "2025-2026",
            "purpose": "Scholarship Application",
            "letter_details": "Trying to request a duplicate certificate for the same year.",
        },
        follow_redirects=True,
    )
    assert b"Certificate already issued for this purpose and academic year." in res_dup.data
