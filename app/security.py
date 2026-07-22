"""Security helpers: authorization decorators, HTML sanitisation, headers."""
import re
from functools import wraps

import bleach
from flask import abort
from flask_login import current_user

# --- Password policy ------------------------------------------------------
PASSWORD_MIN_LEN = 10
_PW_UPPER = re.compile(r"[A-Z]")
_PW_LOWER = re.compile(r"[a-z]")
_PW_DIGIT = re.compile(r"[0-9]")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,32}$")


def validate_password_strength(password: str) -> list[str]:
    """Return a list of human-readable problems (empty list => acceptable)."""
    errors = []
    if len(password) < PASSWORD_MIN_LEN:
        errors.append(f"비밀번호는 최소 {PASSWORD_MIN_LEN}자 이상이어야 합니다.")
    if not _PW_UPPER.search(password):
        errors.append("대문자를 최소 1개 포함해야 합니다.")
    if not _PW_LOWER.search(password):
        errors.append("소문자를 최소 1개 포함해야 합니다.")
    if not _PW_DIGIT.search(password):
        errors.append("숫자를 최소 1개 포함해야 합니다.")
    return errors


# --- HTML sanitisation ----------------------------------------------------
# Free-text fields (bio, product description, chat) are stored as plain text and
# rendered through Jinja2 autoescaping. We additionally strip any tags on input
# as defence-in-depth so a stored value can never carry active markup.
def sanitize_text(value: str | None) -> str:
    if not value:
        return ""
    cleaned = bleach.clean(value, tags=[], attributes={}, strip=True)
    return cleaned.strip()


# --- Authorization decorators --------------------------------------------
def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def apply_security_headers(response):
    """Attach conservative security headers to every response."""
    csp = (
        "default-src 'self'; "
        "img-src 'self' data:; "
        "style-src 'self' 'unsafe-inline'; "
        # Socket.IO client is served from our own /static, so 'self' suffices.
        "script-src 'self'; "
        "connect-src 'self' ws: wss:; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    response.headers.setdefault("Content-Security-Policy", csp)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault(
        "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
    )
    return response
