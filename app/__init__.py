"""Application factory."""
import logging
import os

from flask import Flask, render_template

from config import get_config
from .extensions import db, login_manager, csrf, socketio, limiter
from .security import apply_security_headers


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))

    # Ensure instance + upload folders exist.
    os.makedirs(os.path.join(app.config["BASE_DIR"], "instance"), exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # --- init extensions ---------------------------------------------------
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)
    socketio.init_app(app)

    from .models import User

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(User, user_id)

    # --- blueprints --------------------------------------------------------
    from .main import main_bp
    from .auth import auth_bp
    from .products import products_bp
    from .transfer import transfer_bp
    from .reports import reports_bp
    from .admin import admin_bp
    from .chat import chat_bp  # importing also registers the socketio handlers

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(transfer_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(chat_bp)

    # --- security headers on every response --------------------------------
    app.after_request(apply_security_headers)

    # --- error handlers: never leak stack traces to the client -------------
    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", code=403, message="접근 권한이 없습니다."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="페이지를 찾을 수 없습니다."), 404

    @app.errorhandler(413)
    def too_large(_e):
        return render_template("error.html", code=413, message="업로드 용량이 너무 큽니다 (최대 3MB)."), 413

    @app.errorhandler(429)
    def rate_limited(_e):
        return render_template("error.html", code=429, message="요청이 너무 많습니다. 잠시 후 다시 시도하세요."), 429

    @app.errorhandler(500)
    def server_error(_e):
        app.logger.exception("Unhandled server error")
        return render_template("error.html", code=500, message="서버 오류가 발생했습니다."), 500

    # --- logging -----------------------------------------------------------
    if not app.debug:
        logging.basicConfig(level=logging.INFO)

    # --- create tables + bootstrap admin ----------------------------------
    with app.app_context():
        db.create_all()
        _bootstrap_admin(app)

    return app


def _bootstrap_admin(app: Flask) -> None:
    """Create the admin account from env vars on first run only.

    Admin privileges can never be obtained through the public /register route;
    they exist only via this controlled bootstrap.
    """
    from .models import User

    admin_pw = app.config.get("ADMIN_PASSWORD")
    if not admin_pw:
        return
    username = app.config["ADMIN_USERNAME"]
    if db.session.query(User).filter_by(username=username).first():
        return
    admin = User(username=username, is_admin=True, bio="platform administrator")
    admin.set_password(admin_pw)
    db.session.add(admin)
    db.session.commit()
    app.logger.info("Bootstrapped admin account '%s'.", username)
