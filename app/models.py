"""Database models.

Uses the Flask-SQLAlchemy ORM instead of hand-written SQL strings. Every query
built by the ORM is parameterised, which structurally removes the possibility
of SQL injection (CWE-89) across the whole application.
"""
import uuid
from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from .extensions import db


def _uuid() -> str:
    return uuid.uuid4().hex


class User(UserMixin, db.Model):
    __tablename__ = "user"

    id = db.Column(db.String(32), primary_key=True, default=_uuid)
    username = db.Column(db.String(32), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    bio = db.Column(db.String(500), default="", nullable=False)
    # balance is stored as an integer number of KRW (원) to avoid float rounding.
    balance = db.Column(db.Integer, default=0, nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_active_account = db.Column(db.Boolean, default=True, nullable=False)  # False => dormant
    failed_logins = db.Column(db.Integer, default=0, nullable=False)
    locked_until = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    products = db.relationship("Product", backref="seller", lazy=True)

    # --- password handling (never store plaintext) ------------------------
    def set_password(self, password: str) -> None:
        # Werkzeug default is a salted PBKDF2-SHA256 hash.
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    # Flask-Login uses this to decide whether the account may log in.
    @property
    def is_active(self) -> bool:  # type: ignore[override]
        return self.is_active_account

    def get_id(self) -> str:
        return self.id


class Product(db.Model):
    __tablename__ = "product"

    id = db.Column(db.String(32), primary_key=True, default=_uuid)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.String(2000), nullable=False)
    price = db.Column(db.Integer, nullable=False)  # KRW, non-negative
    image_filename = db.Column(db.String(120), nullable=True)
    seller_id = db.Column(db.String(32), db.ForeignKey("user.id"), nullable=False)
    is_blocked = db.Column(db.Boolean, default=False, nullable=False)
    is_sold = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Report(db.Model):
    __tablename__ = "report"

    id = db.Column(db.String(32), primary_key=True, default=_uuid)
    reporter_id = db.Column(db.String(32), db.ForeignKey("user.id"), nullable=False)
    target_type = db.Column(db.String(16), nullable=False)  # 'user' | 'product'
    target_id = db.Column(db.String(32), nullable=False)
    reason = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # A user may report a given target only once (prevents report-count gaming).
    __table_args__ = (
        db.UniqueConstraint("reporter_id", "target_type", "target_id", name="uq_one_report"),
    )


class Message(db.Model):
    __tablename__ = "message"

    id = db.Column(db.String(32), primary_key=True, default=_uuid)
    sender_id = db.Column(db.String(32), db.ForeignKey("user.id"), nullable=False)
    # recipient_id NULL => public/global chat; otherwise a private 1:1 message.
    recipient_id = db.Column(db.String(32), db.ForeignKey("user.id"), nullable=True)
    content = db.Column(db.String(1000), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Transaction(db.Model):
    __tablename__ = "transaction"

    id = db.Column(db.String(32), primary_key=True, default=_uuid)
    sender_id = db.Column(db.String(32), db.ForeignKey("user.id"), nullable=False)
    receiver_id = db.Column(db.String(32), db.ForeignKey("user.id"), nullable=False)
    amount = db.Column(db.Integer, nullable=False)  # positive KRW
    memo = db.Column(db.String(200), default="", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
