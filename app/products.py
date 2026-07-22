"""Product management: create, view, list, search, edit, delete, mark sold."""
import os
import uuid

from flask import (
    Blueprint, render_template, redirect, url_for, flash, request, abort, current_app
)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from .extensions import db, limiter
from .models import Product
from .forms import ProductForm
from .security import sanitize_text

products_bp = Blueprint("products", __name__)


def _sniff_image_type(header: bytes) -> str | None:
    """Return a normalised image type from magic bytes, or None if not an image.

    Replaces the deprecated stdlib ``imghdr`` module (removed in Python 3.13)
    with an explicit allow-list of image signatures.
    """
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if header.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if header.startswith(b"GIF87a") or header.startswith(b"GIF89a"):
        return "gif"
    if header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    return None


def _save_image(file_storage) -> str | None:
    """Validate and store an uploaded image, returning the stored filename.

    Defence layers:
      * extension allow-list (from the form validator + here),
      * content sniffing with imghdr so a renamed .exe is rejected,
      * a server-generated random filename (never trust the client name),
      * size is bounded globally by MAX_CONTENT_LENGTH.
    """
    if not file_storage or file_storage.filename == "":
        return None

    allowed = current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
    original = secure_filename(file_storage.filename)
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in allowed:
        raise ValueError("허용되지 않는 파일 형식입니다.")

    # Verify the real content is an image, not just the extension.
    header = file_storage.stream.read(32)
    file_storage.stream.seek(0)
    kind = _sniff_image_type(header)
    normalized = "jpg" if ext == "jpeg" else ext
    if kind is None or kind != normalized:
        raise ValueError("이미지 파일이 아닙니다.")

    stored_name = f"{uuid.uuid4().hex}.{ext}"
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored_name)
    file_storage.save(path)
    return stored_name


@products_bp.route("/product/new", methods=["GET", "POST"])
@login_required
@limiter.limit("30 per hour", methods=["POST"])
def new_product():
    form = ProductForm()
    if form.validate_on_submit():
        try:
            image_name = _save_image(form.image.data)
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("product_form.html", form=form, mode="new")

        product = Product(
            title=sanitize_text(form.title.data),
            description=sanitize_text(form.description.data),
            price=form.price.data,
            image_filename=image_name,
            seller_id=current_user.id,
        )
        db.session.add(product)
        db.session.commit()
        flash("상품이 등록되었습니다.", "success")
        return redirect(url_for("products.detail", product_id=product.id))
    return render_template("product_form.html", form=form, mode="new")


@products_bp.route("/product/<product_id>")
@login_required
def detail(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    # Blocked products are visible only to their owner or an admin.
    if product.is_blocked and not (current_user.is_admin or product.seller_id == current_user.id):
        abort(404)
    return render_template("product_detail.html", product=product)


@products_bp.route("/my/products")
@login_required
def my_products():
    products = (
        db.session.query(Product)
        .filter_by(seller_id=current_user.id)
        .order_by(Product.created_at.desc())
        .all()
    )
    return render_template("my_products.html", products=products)


@products_bp.route("/product/<product_id>/edit", methods=["GET", "POST"])
@login_required
def edit_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    # Ownership check prevents editing another user's product (IDOR, CWE-639).
    if product.seller_id != current_user.id and not current_user.is_admin:
        abort(403)

    form = ProductForm(obj=product)
    if form.validate_on_submit():
        try:
            image_name = _save_image(form.image.data)
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("product_form.html", form=form, mode="edit", product=product)

        product.title = sanitize_text(form.title.data)
        product.description = sanitize_text(form.description.data)
        product.price = form.price.data
        if image_name:
            product.image_filename = image_name
        db.session.commit()
        flash("상품이 수정되었습니다.", "success")
        return redirect(url_for("products.detail", product_id=product.id))
    return render_template("product_form.html", form=form, mode="edit", product=product)


@products_bp.route("/product/<product_id>/delete", methods=["POST"])
@login_required
def delete_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    if product.seller_id != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(product)
    db.session.commit()
    flash("상품이 삭제되었습니다.", "success")
    return redirect(url_for("products.my_products"))


@products_bp.route("/product/<product_id>/sold", methods=["POST"])
@login_required
def mark_sold(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    if product.seller_id != current_user.id:
        abort(403)
    product.is_sold = True
    db.session.commit()
    flash("판매 완료로 표시했습니다.", "success")
    return redirect(url_for("products.detail", product_id=product.id))


@products_bp.route("/search")
@login_required
def search():
    # Query is bound as a parameter by the ORM's .like(), so no SQLi is possible.
    q = (request.args.get("q") or "").strip()[:100]
    products = []
    if q:
        like = f"%{q}%"
        products = (
            db.session.query(Product)
            .filter(Product.is_blocked == False)  # noqa: E712
            .filter(Product.is_sold == False)      # noqa: E712
            .filter(db.or_(Product.title.like(like), Product.description.like(like)))
            .order_by(Product.created_at.desc())
            .limit(50)
            .all()
        )
    return render_template("search.html", products=products, q=q)
