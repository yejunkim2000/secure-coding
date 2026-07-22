"""Wallet: simulated deposit and user-to-user money transfer."""
from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy.exc import SQLAlchemyError

from .extensions import db, limiter
from .models import User, Transaction
from .forms import TransferForm, DepositForm
from .security import sanitize_text

transfer_bp = Blueprint("transfer", __name__)


@transfer_bp.route("/wallet")
@login_required
def wallet():
    transfer_form = TransferForm()
    deposit_form = DepositForm()
    txns = (
        db.session.query(Transaction)
        .filter(
            db.or_(
                Transaction.sender_id == current_user.id,
                Transaction.receiver_id == current_user.id,
            )
        )
        .order_by(Transaction.created_at.desc())
        .limit(50)
        .all()
    )
    # Build id->username map for display without leaking full user objects.
    ids = {t.sender_id for t in txns} | {t.receiver_id for t in txns}
    names = {
        u.id: u.username
        for u in db.session.query(User).filter(User.id.in_(ids or [""])).all()
    }
    return render_template(
        "wallet.html",
        transfer_form=transfer_form,
        deposit_form=deposit_form,
        txns=txns,
        names=names,
    )


@transfer_bp.route("/wallet/deposit", methods=["POST"])
@login_required
@limiter.limit("20 per hour", methods=["POST"])
def deposit():
    form = DepositForm()
    if form.validate_on_submit():
        current_user.balance += int(form.amount.data)
        db.session.commit()
        flash(f"{form.amount.data:,}원이 충전되었습니다.", "success")
    else:
        flash("충전 금액을 확인해 주세요.", "danger")
    return redirect(url_for("transfer.wallet"))


@transfer_bp.route("/wallet/transfer", methods=["POST"])
@login_required
@limiter.limit("30 per hour", methods=["POST"])
def transfer():
    form = TransferForm()
    if not form.validate_on_submit():
        flash("입력값을 확인해 주세요.", "danger")
        return redirect(url_for("transfer.wallet"))

    amount = int(form.amount.data)
    to_username = form.to_username.data.strip()
    memo = sanitize_text(form.memo.data)[:200]

    if amount <= 0:
        flash("금액은 1원 이상이어야 합니다.", "danger")
        return redirect(url_for("transfer.wallet"))

    recipient = db.session.query(User).filter_by(username=to_username).first()
    if recipient is None:
        flash("받는 사람을 찾을 수 없습니다.", "danger")
        return redirect(url_for("transfer.wallet"))
    if recipient.id == current_user.id:
        flash("자기 자신에게는 송금할 수 없습니다.", "danger")
        return redirect(url_for("transfer.wallet"))
    if not recipient.is_active_account:
        flash("휴면 계정으로는 송금할 수 없습니다.", "danger")
        return redirect(url_for("transfer.wallet"))

    try:
        # Re-read both rows inside the transaction and lock them so two
        # concurrent transfers cannot both pass the balance check and drive the
        # balance negative (race condition / TOCTOU, CWE-362).
        sender = (
            db.session.query(User)
            .filter_by(id=current_user.id)
            .with_for_update()
            .one()
        )
        locked_recipient = (
            db.session.query(User)
            .filter_by(id=recipient.id)
            .with_for_update()
            .one()
        )
        if sender.balance < amount:
            db.session.rollback()
            flash("잔액이 부족합니다.", "danger")
            return redirect(url_for("transfer.wallet"))

        sender.balance -= amount
        locked_recipient.balance += amount
        db.session.add(
            Transaction(
                sender_id=sender.id,
                receiver_id=locked_recipient.id,
                amount=amount,
                memo=memo,
            )
        )
        db.session.commit()
        flash(f"{to_username}님에게 {amount:,}원을 송금했습니다.", "success")
    except SQLAlchemyError:
        db.session.rollback()
        flash("송금 처리 중 오류가 발생했습니다. 다시 시도해 주세요.", "danger")

    return redirect(url_for("transfer.wallet"))
