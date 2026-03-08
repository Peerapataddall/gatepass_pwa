import os
from flask import Flask, render_template

from config import Config
from app.extensions import db, migrate, login_manager
from app.models import User


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    from app.blueprints.auth import bp as auth_bp
    from app.blueprints.guard import bp as guard_bp
    from app.blueprints.resident import bp as resident_bp
    from app.blueprints.admin import bp as admin_bp
    from app.blueprints.public import bp as public_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(guard_bp)
    app.register_blueprint(resident_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(public_bp)

    @app.route("/")
    def home():
        return render_template("home.html", page_title="หน้าแรกระบบรถเข้า-ออก")

    return app


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))