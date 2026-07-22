"""WTForms definitions.

Using Flask-WTF gives two things for free on every form:
  * a CSRF token (validated server-side) — closes CWE-352, and
  * declarative server-side input validation (length, type, range).
"""
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import (
    StringField, PasswordField, TextAreaField, IntegerField, SubmitField, SelectField
)
from wtforms.validators import (
    DataRequired, Length, NumberRange, Regexp, EqualTo, Optional
)

from .security import USERNAME_RE


class RegisterForm(FlaskForm):
    username = StringField(
        "아이디",
        validators=[
            DataRequired(),
            Regexp(USERNAME_RE, message="아이디는 영문/숫자/밑줄 3~32자여야 합니다."),
        ],
    )
    password = PasswordField("비밀번호", validators=[DataRequired(), Length(min=10, max=128)])
    confirm = PasswordField(
        "비밀번호 확인",
        validators=[DataRequired(), EqualTo("password", message="비밀번호가 일치하지 않습니다.")],
    )
    submit = SubmitField("회원가입")


class LoginForm(FlaskForm):
    username = StringField("아이디", validators=[DataRequired(), Length(max=32)])
    password = PasswordField("비밀번호", validators=[DataRequired(), Length(max=128)])
    submit = SubmitField("로그인")


class ProfileForm(FlaskForm):
    bio = TextAreaField("소개글", validators=[Optional(), Length(max=500)])
    submit = SubmitField("소개글 저장")


class PasswordChangeForm(FlaskForm):
    current_password = PasswordField("현재 비밀번호", validators=[DataRequired()])
    new_password = PasswordField("새 비밀번호", validators=[DataRequired(), Length(min=10, max=128)])
    confirm = PasswordField(
        "새 비밀번호 확인",
        validators=[DataRequired(), EqualTo("new_password", message="비밀번호가 일치하지 않습니다.")],
    )
    submit = SubmitField("비밀번호 변경")


class ProductForm(FlaskForm):
    title = StringField("상품명", validators=[DataRequired(), Length(min=1, max=120)])
    description = TextAreaField("상품 설명", validators=[DataRequired(), Length(min=1, max=2000)])
    price = IntegerField(
        "가격 (원)",
        validators=[DataRequired(), NumberRange(min=0, max=1_000_000_000, message="가격은 0~10억 원 사이여야 합니다.")],
    )
    image = FileField(
        "상품 사진",
        validators=[Optional(), FileAllowed(["png", "jpg", "jpeg", "gif", "webp"], "이미지 파일만 업로드할 수 있습니다.")],
    )
    submit = SubmitField("저장")


class ReportForm(FlaskForm):
    target_type = SelectField(
        "신고 대상", choices=[("product", "상품"), ("user", "사용자")], validators=[DataRequired()]
    )
    target_id = StringField("대상 ID", validators=[DataRequired(), Length(max=32)])
    reason = TextAreaField("신고 사유", validators=[DataRequired(), Length(min=5, max=500)])
    submit = SubmitField("신고하기")


class TransferForm(FlaskForm):
    to_username = StringField("받는 사람 아이디", validators=[DataRequired(), Length(max=32)])
    amount = IntegerField(
        "금액 (원)",
        validators=[DataRequired(), NumberRange(min=1, max=1_000_000_000, message="금액은 1원 이상이어야 합니다.")],
    )
    memo = StringField("메모", validators=[Optional(), Length(max=200)])
    submit = SubmitField("송금")


class DepositForm(FlaskForm):
    """Simulated top-up so transfers can be demonstrated without a real PG."""
    amount = IntegerField(
        "충전 금액 (원)",
        validators=[DataRequired(), NumberRange(min=1, max=10_000_000)],
    )
    submit = SubmitField("충전")
