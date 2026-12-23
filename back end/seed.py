"""
Seed script to create demo accounts for local testing:
- Student:   username=student1   password=Student@123
- Student 2: username=student2   password=Student@123
- Incharge:  username=incharge1  password=Incharge@123
- Admin:     username=admin1     password=Admin@123

Run: python seed.py
"""
from werkzeug.security import generate_password_hash
from app import create_app
from database import db_cursor


DEMO_USERS = [
    {
        "username": "student1",
        "email": "aarav.sharma@college.edu",
        "password": "Student@123",
        "full_name": "Aarav Sharma",
        "role": "student",
        "department": "Computer Science and Engineering",
        "profile": {
            "register_number": "22CS101",
            "department": "Computer Science and Engineering",
            "academic_year": "2025-2026",
            "semester": "6th Semester",
            "phone": "9876543210",
        },
    },
    {
        "username": "student2",
        "email": "priya.nair@college.edu",
        "password": "Student@123",
        "full_name": "Priya Nair",
        "role": "student",
        "department": "Computer Science and Engineering",
        "profile": {
            "register_number": "22CS102",
            "department": "Computer Science and Engineering",
            "academic_year": "2025-2026",
            "semester": "6th Semester",
            "phone": "9876543211",
        },
    },
    {
        "username": "incharge1",
        "email": "meera.krishnan@college.edu",
        "password": "Incharge@123",
        "full_name": "Prof. Meera Krishnan",
        "role": "incharge",
        "department": "Computer Science and Engineering",
    },
    {
        "username": "admin1",
        "email": "admin@college.edu",
        "password": "Admin@123",
        "full_name": "Dr. Rajesh Verma",
        "role": "admin",
        "department": "Administration",
    },
]


def seed_demo_data():
    with db_cursor(dictionary=True, commit=True) as cur:
        for u in DEMO_USERS:
            cur.execute("SELECT id FROM users WHERE username = %s", (u["username"],))
            existing = cur.fetchone()
            if existing:
                user_id = existing["id"]
            else:
                cur.execute(
                    """
                    INSERT INTO users (username, email, password_hash, full_name, role, department)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        u["username"],
                        u["email"],
                        generate_password_hash(u["password"]),
                        u["full_name"],
                        u["role"],
                        u["department"],
                    ),
                )
                user_id = cur.lastrowid

            if u["role"] == "student" and "profile" in u:
                p = u["profile"]
                cur.execute("SELECT id FROM student_profiles WHERE user_id = %s", (user_id,))
                if not cur.fetchone():
                    cur.execute(
                        """
                        INSERT INTO student_profiles
                            (user_id, register_number, department, academic_year, semester, phone)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (
                            user_id,
                            p["register_number"],
                            p["department"],
                            p["academic_year"],
                            p["semester"],
                            p["phone"],
                        ),
                    )
    print("Demo users and student profiles seeded successfully.")


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        seed_demo_data()
