import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-smart-bonafide-change-in-production")
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "smart_bonafide")

    COLLEGE_NAME = os.getenv(
        "COLLEGE_NAME", "Smart Institute of Engineering and Technology"
    )
    COLLEGE_ADDRESS = os.getenv(
        "COLLEGE_ADDRESS", "123 Academic Avenue, Knowledge Park, India - 600001"
    )
    COLLEGE_TAGLINE = os.getenv(
        "COLLEGE_TAGLINE",
        "Affiliated to State Technical University | Accredited with 'A' Grade",
    )
    PRINCIPAL_TITLE = os.getenv(
        "PRINCIPAL_TITLE", "Principal / Authorized Signatory"
    )


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
