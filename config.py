"""Application configuration.

Security-relevant settings are read from environment variables so that no
secret is ever hard-coded in the source tree (unlike the course starter which
used ``app.config['SECRET_KEY'] = 'secret!'``).
"""
import os
from datetime import timedelta


def _get_bool(name: str, default: bool) -> bool:
    val = os.environ.get(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


class BaseConfig:
    # --- Secrets -----------------------------------------------------------
    # Never hard-code the secret key. In development a random key is generated
    # per-process (sessions reset on restart, which is acceptable locally);
    # in production SECRET_KEY MUST be provided or start-up aborts.
    SECRET_KEY = os.environ.get("SECRET_KEY") or os.urandom(32)

    # --- Database ----------------------------------------------------------
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "instance", "market.db")
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # --- Session / cookies -------------------------------------------------
    SESSION_COOKIE_HTTPONLY = True          # JS cannot read the session cookie
    SESSION_COOKIE_SAMESITE = "Lax"         # CSRF hardening for cross-site GETs
    SESSION_COOKIE_SECURE = _get_bool("SESSION_COOKIE_SECURE", False)  # True behind HTTPS
    PERMANENT_SESSION_LIFETIME = timedelta(hours=6)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"

    # --- CSRF --------------------------------------------------------------
    WTF_CSRF_TIME_LIMIT = None              # token valid for the whole session

    # --- File uploads ------------------------------------------------------
    MAX_CONTENT_LENGTH = 3 * 1024 * 1024    # 3 MB cap on any request body
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "app", "static", "uploads")
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

    # --- Domain rules ------------------------------------------------------
    PRODUCT_REPORT_BLOCK_THRESHOLD = int(os.environ.get("PRODUCT_REPORT_BLOCK_THRESHOLD", "3"))
    USER_REPORT_DORMANT_THRESHOLD = int(os.environ.get("USER_REPORT_DORMANT_THRESHOLD", "5"))
    MAX_FAILED_LOGINS = int(os.environ.get("MAX_FAILED_LOGINS", "5"))
    ACCOUNT_LOCK_MINUTES = int(os.environ.get("ACCOUNT_LOCK_MINUTES", "15"))

    # --- Admin bootstrap (first run only) ---------------------------------
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")  # if unset, no admin auto-created


class DevelopmentConfig(BaseConfig):
    DEBUG = True
    TESTING = False


class ProductionConfig(BaseConfig):
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = _get_bool("SESSION_COOKIE_SECURE", True)

    def __init__(self):
        # Fail fast: refuse to run in production without an explicit secret key.
        if not os.environ.get("SECRET_KEY"):
            raise RuntimeError(
                "SECRET_KEY environment variable is required in production."
            )


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = False                # disable CSRF only for the test client
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SECRET_KEY = "testing-key-not-secret"


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config(name: str | None = None):
    name = name or os.environ.get("FLASK_ENV", "development")
    cfg = config_by_name.get(name, DevelopmentConfig)
    return cfg() if isinstance(cfg, type) and name == "production" else cfg
