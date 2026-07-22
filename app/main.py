"""Index and dashboard."""
from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user

from .extensions import db
from .models import Product

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("index.html")


@main_bp.route("/dashboard")
@login_required
def dashboard():
    # Only show products that are neither blocked nor sold on the landing feed.
    products = (
        db.session.query(Product)
        .filter_by(is_blocked=False, is_sold=False)
        .order_by(Product.created_at.desc())
        .limit(50)
        .all()
    )
    return render_template("dashboard.html", products=products)
