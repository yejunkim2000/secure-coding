"""Shared Flask extension instances.

Kept in a separate module so blueprints can import them without creating a
circular dependency on the application factory.
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf import CSRFProtect
from flask_socketio import SocketIO
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()

# threading async mode avoids an eventlet/gevent build dependency and works
# identically on Windows dev machines and the course's Ubuntu environment.
socketio = SocketIO(cors_allowed_origins=[], async_mode="threading")

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["600 per hour"],
    storage_uri="memory://",
)

login_manager.login_view = "auth.login"
login_manager.login_message = "로그인이 필요합니다."
login_manager.session_protection = "strong"  # ties session to client fingerprint
