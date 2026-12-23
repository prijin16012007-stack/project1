# Smart Bonafide Certificate System with Intelligent Error Detection and Certificate Reuse

## 1. Project Introduction
The **Smart Bonafide Certificate System** is a web-based college administration portal built with **Python (Flask)**, **MySQL 8**, and **Bootstrap 5**. It allows students to apply for Bonafide Certificates online, enables Class Incharges and Administrators to verify and approve requests in a structured two-tier workflow, prevents invalid applications using rule-based error detection, and blocks duplicate certificate issuance for the same student, purpose, and academic year.

---

## 2. Project Objectives
- Replace manual paper-based Bonafide Certificate requests with an online workflow.
- Provide dedicated, role-protected dashboards for **Students**, **Class Incharges**, and **Administrators**.
- Detect incomplete, inconsistent, or malformed application data before submission (rule-based Intelligent Error Detection).
- Enforce **Certificate Reuse & Duplicate Detection** at both the application and database levels so a student cannot be issued multiple certificates for the same purpose and academic year.
- Generate clean, print-ready Bonafide Certificates with unique certificate numbers that can be printed or saved as PDF via the browser.

---

## 3. Technologies Used
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Bootstrap Icons
- **Backend:** Python 3, Flask, Flask-WTF (CSRF protection), Werkzeug (password hashing)
- **Database:** MySQL Server 8 (`mysql-connector-python`)
- **Testing:** `pytest`

---

## 4. Software Requirements (Windows 11)
1. **Python 3.10 or higher** (with `pip` included)
2. **MySQL Server 8** (with `smart_bonafide` database created)
3. A modern web browser (Google Chrome, Microsoft Edge, or Firefox)

---

## 5. Project Folder Structure
```text
smart-bonafide-system/
├── README.md
├── .gitignore
├── front end/                  # Static frontend reference / backup
│   └── index.html
└── back end/
    ├── app.py                  # Flask application factory & entry point
    ├── config.py               # Environment-based configuration
    ├── database.py             # MySQL connection helper & audit logging
    ├── auth_utils.py           # Login & role-based access decorators
    ├── validators.py           # Intelligent Error Detection & Duplicate Check
    ├── seed.py                 # Demo accounts seeder
    ├── schema.sql              # MySQL 8 tables, indexes, and constraints
    ├── requirements.txt        # Python dependencies
    ├── .env.example            # Template for local environment variables
    ├── routes/
    │   ├── auth.py             # Login, logout, dashboard redirect
    │   ├── student.py          # Student dashboard, apply, duplicate API, view cert
    │   ├── incharge.py         # Class Incharge dashboard & review
    │   └── admin.py            # Admin dashboard, issue cert, history, reports
    ├── static/
    │   ├── css/style.css       # Blue & white theme + print certificate CSS
    │   └── js/app.js           # Role switcher, live validation, duplicate warning
    ├── templates/              # Jinja2 Bootstrap 5 HTML templates
    └── tests/
        └── test_bonafide_system.py
```

---

## 6. Database Configuration (`smart_bonafide`)
This project uses your existing MySQL database named **`smart_bonafide`** (it never drops or deletes your database).

1. Open **Command Prompt (cmd)** or **MySQL Command Line Client** and load the tables from `schema.sql`:
   ```cmd
   cd "back end"
   mysql -u root -p smart_bonafide < schema.sql
   ```
   *(Enter your MySQL root password when prompted.)*

2. Create your local `.env` file inside the `back end` folder by copying `.env.example`:
   ```cmd
   copy .env.example .env
   ```

3. Open `back end\.env` in Notepad and enter your local MySQL credentials:
   ```env
   SECRET_KEY=put-any-random-secret-string-here
   DB_HOST=localhost
   DB_PORT=3306
   DB_USER=root
   DB_PASSWORD=your_actual_mysql_password
   DB_NAME=smart_bonafide
   ```
   > **Security Note:** `.env` is listed in `.gitignore` so your password is never committed to Git.

---

## 7. Step-by-Step Installation & Setup (Windows 11)

Open **Command Prompt** in the main project folder and run these commands one by one:

1. **Go to the backend folder:**
   ```cmd
   cd "back end"
   ```

2. **Create a Python virtual environment:**
   ```cmd
   python -m venv .venv
   ```

3. **Activate the virtual environment:**
   ```cmd
   .venv\Scripts\activate
   ```
   *(You will see `(.venv)` at the start of your command line.)*

4. **Install all required Python packages:**
   ```cmd
   pip install -r requirements.txt
   ```

5. **Seed the demo login accounts into `smart_bonafide`:**
   ```cmd
   python seed.py
   ```

---

## 8. How to Run the Project on Windows

1. Make sure you are inside `back end` with `(.venv)` activated:
   ```cmd
   .venv\Scripts\activate
   python app.py
   ```
2. You should see output like:
   ```text
   * Running on http://127.0.0.1:5000
   ```
3. Open your web browser and go to:
   **`http://127.0.0.1:5000`**

---

## 9. Demo Login Accounts
After running `python seed.py`, you can log in using these local demo accounts (or use the quick-fill buttons on the login page):

| Role | Username | Password | Details |
| :--- | :--- | :--- | :--- |
| **Student 1** | `student1` | `Student@123` | Aarav Sharma (`22CS101`, CSE) |
| **Student 2** | `student2` | `Student@123` | Priya Nair (`22CS102`, CSE) |
| **Class Incharge** | `incharge1` | `Incharge@123` | Prof. Meera Krishnan (CSE) |
| **Admin** | `admin1` | `Admin@123` | Dr. Rajesh Verma |

---

## 10. Project Modules & Validation Rules

### Application Workflow
1. **Student** logs in and submits a Bonafide application (`Pending Incharge`).
2. **Class Incharge** verifies student details and either **Approves** (`Pending Admin`) or **Rejects** (`Rejected` with mandatory remarks).
3. **Admin** verifies the forwarded application, runs a duplicate certificate check, and either **Approves & Issues** (`Issued` + generates certificate) or **Rejects** (`Rejected` with mandatory remarks).

### Rule-Based Intelligent Error Detection (`validators.py`)
*(Note: This module uses deterministic, rule-based server-side and client-side validation—not an AI/ML model.)*
- **Empty Required Fields:** Rejects missing name, register number, department, academic year, purpose, or letter details.
- **Register Number Format:** Must be 6–20 uppercase alphanumeric characters containing both letters and digits (e.g., `22CS101`).
- **Student Profile Consistency:** Verifies that the submitted register number and department match the student's `student_profiles` record.
- **Academic Year Validation:** Must follow `YYYY-YYYY` where the end year is `start_year + 1` (e.g., `2025-2026`).
- **Purpose & Letter Details Completeness:** Ensures purpose is meaningful (minimum 4 chars, not purely numeric) and letter details are at least 15 characters and not a repeat of the purpose.

### Certificate Reuse & Duplicate Detection
- Checks both `certificates` and active `bonafide_requests` for `(register_number, purpose_normalized, academic_year)`.
- Enforced in the frontend (live warning), backend (`validators.py` & `admin.py`), and database (`UNIQUE KEY uq_issued_certificate_reuse` on `certificates`).
- Displays: **`"Certificate already issued for this purpose and academic year."`**
- **Rejected** applications do **not** block the student from applying again.

---

## 11. Running Automated Tests
From the `back end` folder with `(.venv)` activated:
```cmd
pytest -v
```
This runs all 12 tests covering logins, role-based access control, validation rules, Class Incharge & Admin workflows, certificate generation, duplicate detection, re-application after rejection, and database connectivity.
