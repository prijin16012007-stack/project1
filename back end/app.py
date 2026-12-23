from flask import Flask
from flask_wtf.csrf import CSRFProtect
from config import Config
from database import check_db_connection
from routes.auth import auth_bp
from routes.student import student_bp
from routes.incharge import incharge_bp
from routes.admin import admin_bp

csrf = CSRFProtect()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    csrf.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(incharge_bp)
    app.register_blueprint(admin_bp)

    @app.route("/health")
    def health():
        ok, msg = check_db_connection()
        return {"status": "ok" if ok else "error", "database": msg}, (200 if ok else 500)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
