"""Admin panel: manage users, products and reports.

Every view is gated by @admin_required, and the underlying is_admin flag can
only be set by the controlled bootstrap in the app factory — never through any
user-facing route.
"""
from flask import Blueprint, render_template, redirect, url_for, flash, abort
from flask_login import login_required, current_user

from .extensions import db
from .models import User, Product, Report
from .security import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@login_required
@admin_required
def index():
    stats = {
        "users": db.session.query(User).count(),
        "products": db.session.query(Product).count(),
        "reports": db.session.query(Report).count(),
        "dormant": db.session.query(User).filter_by(is_active_account=False).count(),
        "blocked": db.session.query(Product).filter_by(is_blocked=True).count(),
    }
    return render_template("admin/index.html", stats=stats)


@admin_bp.route("/users")
@login_required
@admin_required
def users():
    users = db.session.query(User).order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=users)


@admin_bp.route("/products")
@login_required
@admin_required
def products():
    products = db.session.query(Product).order_by(Product.created_at.desc()).all()
    return render_template("admin/products.html", products=products)


@admin_bp.route("/reports")
@login_required
@admin_required
def reports():
    reports = db.session.query(Report).order_by(Report.created_at.desc()).all()
    return render_template("admin/reports.html", reports=reports)


@admin_bp.route("/user/<user_id>/toggle", methods=["POST"])
@login_required
@admin_required
def toggle_user(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.is_admin:
        flash("관리자 계정은 상태를 변경할 수 없습니다.", "danger")
        return redirect(url_for("admin.users"))
    user.is_active_account = not user.is_active_account
    db.session.commit()
    flash("사용자 상태가 변경되었습니다.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/product/<product_id>/toggle", methods=["POST"])
@login_required
@admin_required
def toggle_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    product.is_blocked = not product.is_blocked
    db.session.commit()
    flash("상품 상태가 변경되었습니다.", "success")
    return redirect(url_for("admin.products"))


@admin_bp.route("/product/<product_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    db.session.delete(product)
    db.session.commit()
    flash("상품이 삭제되었습니다.", "success")
    return redirect(url_for("admin.products"))
