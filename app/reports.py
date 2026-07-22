"""Reporting and automated moderation (block product / dormant user)."""
from flask import Blueprint, render_template, redirect, url_for, flash, request, current_app
from flask_login import login_required, current_user

from .extensions import db, limiter
from .models import Report, Product, User
from .forms import ReportForm
from .security import sanitize_text

reports_bp = Blueprint("reports", __name__)


def _count_reports(target_type: str, target_id: str) -> int:
    return (
        db.session.query(Report)
        .filter_by(target_type=target_type, target_id=target_id)
        .count()
    )


@reports_bp.route("/report", methods=["GET", "POST"])
@login_required
@limiter.limit("20 per hour", methods=["POST"])
def report():
    form = ReportForm()
    # Allow the report page to be pre-filled from a product/user link.
    if request.method == "GET":
        t = request.args.get("target_type")
        tid = request.args.get("target_id")
        if t in {"product", "user"}:
            form.target_type.data = t
        if tid:
            form.target_id.data = tid[:32]

    if form.validate_on_submit():
        target_type = form.target_type.data
        target_id = form.target_id.data.strip()
        reason = sanitize_text(form.reason.data)

        # Validate the target actually exists and is not the reporter.
        if target_type == "product":
            target = db.session.get(Product, target_id)
        elif target_type == "user":
            target = db.session.get(User, target_id)
        else:
            target = None
        if target is None:
            flash("신고 대상을 찾을 수 없습니다.", "danger")
            return render_template("report.html", form=form)
        if target_type == "user" and target_id == current_user.id:
            flash("자기 자신은 신고할 수 없습니다.", "danger")
            return render_template("report.html", form=form)

        # One report per (reporter, target) — enforced by a UNIQUE constraint.
        existing = (
            db.session.query(Report)
            .filter_by(reporter_id=current_user.id, target_type=target_type, target_id=target_id)
            .first()
        )
        if existing:
            flash("이미 신고한 대상입니다.", "warning")
            return redirect(url_for("main.dashboard"))

        db.session.add(
            Report(
                reporter_id=current_user.id,
                target_type=target_type,
                target_id=target_id,
                reason=reason,
            )
        )
        db.session.commit()

        # Apply automated moderation thresholds.
        _apply_moderation(target_type, target_id)
        flash("신고가 접수되었습니다.", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("report.html", form=form)


def _apply_moderation(target_type: str, target_id: str) -> None:
    count = _count_reports(target_type, target_id)
    if target_type == "product":
        threshold = current_app.config["PRODUCT_REPORT_BLOCK_THRESHOLD"]
        if count >= threshold:
            product = db.session.get(Product, target_id)
            if product and not product.is_blocked:
                product.is_blocked = True
                db.session.commit()
                current_app.logger.info("Product auto-blocked: %s (%d reports)", target_id, count)
    elif target_type == "user":
        threshold = current_app.config["USER_REPORT_DORMANT_THRESHOLD"]
        if count >= threshold:
            user = db.session.get(User, target_id)
            if user and user.is_active_account and not user.is_admin:
                user.is_active_account = False
                db.session.commit()
                current_app.logger.info("User set dormant: %s (%d reports)", target_id, count)
