from contextlib import contextmanager
import mysql.connector
from mysql.connector import Error
from flask import current_app


def get_db_connection(use_database=True):
    """Create and return a new MySQL connection using app configuration."""
    cfg = current_app.config
    conn_kwargs = {
        "host": cfg["DB_HOST"],
        "port": cfg["DB_PORT"],
        "user": cfg["DB_USER"],
        "password": cfg["DB_PASSWORD"],
        "charset": "utf8mb4",
        "autocommit": False,
    }
    if use_database:
        conn_kwargs["database"] = cfg["DB_NAME"]
    return mysql.connector.connect(**conn_kwargs)


@contextmanager
def db_cursor(dictionary=True, commit=False):
    """Context manager that yields a MySQL cursor and handles commit/rollback cleanly."""
    conn = get_db_connection(use_database=True)
    cursor = conn.cursor(dictionary=dictionary)
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()


def check_db_connection():
    """Verify MySQL connectivity and return (ok: bool, message: str)."""
    try:
        conn = get_db_connection(use_database=True)
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.fetchone()
        cur.close()
        conn.close()
        return True, "Connected to MySQL database successfully."
    except Error as exc:
        return False, f"MySQL connection error: {exc}"


def log_audit(user_id, user_role, action, entity_type, entity_id=None, details=None, ip_address=None):
    """Write an entry to audit_logs using parameterized SQL."""
    try:
        with db_cursor(dictionary=False, commit=True) as cur:
            cur.execute(
                """
                INSERT INTO audit_logs
                    (user_id, user_role, action, entity_type, entity_id, details, ip_address)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (user_id, user_role, action, entity_type, entity_id, details, ip_address),
            )
    except Error:
        # Audit logging should not crash primary user flows if DB is temporarily unavailable
        pass
