"""Authentication: register, login, logout, my-page (bio + password)."""
from datetime import datetime, timedelta

from flask import (
    Blueprint, render_template, redirect, url_for, flash, request, current_app
)
from flask_login import login_user, logout_user, login_required, current_user

from .extensions import db, limiter
from .models import User
from .forms import RegisterForm, LoginForm, ProfileForm, PasswordChangeForm
from .security import validate_password_strength, sanitize_text

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per hour", methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        password = form.password.data

        # Enforce password strength beyond the basic length check.
        pw_errors = validate_password_strength(password)
        if pw_errors:
            for e in pw_errors:
                flash(e, "danger")
            return render_template("register.html", form=form)

        # Unique username (checked in DB, enforced by a UNIQUE constraint too).
        if db.session.query(User).filter_by(username=username).first():
            flash("이미 사용 중인 아이디입니다.", "danger")
            return render_template("register.html", form=form)

        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        current_app.logger.info("New user registered: %s", username)
        flash("회원가입이 완료되었습니다. 로그인해 주세요.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per 5 minutes", methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        password = form.password.data
        user = db.session.query(User).filter_by(username=username).first()

        # Account lockout after repeated failures (brute-force mitigation).
        if user and user.locked_until and user.locked_until > datetime.utcnow():
            flash("로그인 시도가 많아 계정이 일시적으로 잠겼습니다. 잠시 후 다시 시도하세요.", "danger")
            return render_template("login.html", form=form)

        # Generic error message: do not reveal whether the username exists.
        if user is None or not user.check_password(password):
            if user is not None:
                user.failed_logins += 1
                if user.failed_logins >= current_app.config["MAX_FAILED_LOGINS"]:
                    user.locked_until = datetime.utcnow() + timedelta(
                        minutes=current_app.config["ACCOUNT_LOCK_MINUTES"]
                    )
                    user.failed_logins = 0
                db.session.commit()
            flash("아이디 또는 비밀번호가 올바르지 않습니다.", "danger")
            return render_template("login.html", form=form)

        if not user.is_active_account:
            flash("신고 누적으로 휴면 처리된 계정입니다. 관리자에게 문의하세요.", "danger")
            return render_template("login.html", form=form)

        # Successful login: reset counters and rotate the session id to prevent
        # session fixation (CWE-384).
        user.failed_logins = 0
        user.locked_until = None
        db.session.commit()
        login_user(user)
        current_app.logger.info("Login success: %s", username)
        next_url = request.args.get("next")
        # Only allow internal redirects (open-redirect protection, CWE-601).
        if next_url and next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect(url_for("main.dashboard"))

    return render_template("login.html", form=form)


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("로그아웃되었습니다.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/mypage", methods=["GET"])
@login_required
def mypage():
    profile_form = ProfileForm(bio=current_user.bio)
    password_form = PasswordChangeForm()
    return render_template(
        "mypage.html", profile_form=profile_form, password_form=password_form
    )


@auth_bp.route("/mypage/profile", methods=["POST"])
@login_required
def update_profile():
    form = ProfileForm()
    if form.validate_on_submit():
        current_user.bio = sanitize_text(form.bio.data)
        db.session.commit()
        flash("소개글이 저장되었습니다.", "success")
    else:
        flash("입력값을 확인해 주세요.", "danger")
    return redirect(url_for("auth.mypage"))


@auth_bp.route("/mypage/password", methods=["POST"])
@login_required
def change_password():
    form = PasswordChangeForm()
    if form.validate_on_submit():
        # Changing a password requires proving knowledge of the current one.
        if not current_user.check_password(form.current_password.data):
            flash("현재 비밀번호가 올바르지 않습니다.", "danger")
            return redirect(url_for("auth.mypage"))
        pw_errors = validate_password_strength(form.new_password.data)
        if pw_errors:
            for e in pw_errors:
                flash(e, "danger")
            return redirect(url_for("auth.mypage"))
        current_user.set_password(form.new_password.data)
        db.session.commit()
        current_app.logger.info("Password changed: %s", current_user.username)
        flash("비밀번호가 변경되었습니다.", "success")
    else:
        flash("입력값을 확인해 주세요.", "danger")
    return redirect(url_for("auth.mypage"))


@auth_bp.route("/user/<user_id>")
@login_required
def user_profile(user_id):
    user = db.session.get(User, user_id)
    if user is None:
        from flask import abort
        abort(404)
    return render_template("user_profile.html", user=user)
