"""Real-time chat: a public global room plus private 1:1 messaging.

Authorisation is enforced inside every socket handler because WebSocket events
are not covered by the HTTP CSRF/login decorators. Unauthenticated sockets are
disconnected, and message content is sanitised and length-limited server-side.
"""
import time
from collections import defaultdict, deque

from flask import Blueprint, render_template, abort, request
from flask_login import current_user, login_required
from flask_socketio import join_room, emit, disconnect

from .extensions import db, socketio
from .models import Message, User
from .security import sanitize_text

chat_bp = Blueprint("chat", __name__)

GLOBAL_ROOM = "global"
MAX_MESSAGE_LEN = 1000

# Simple in-memory per-user rate limiter for socket messages (spam control).
_MSG_TIMES: dict[str, deque] = defaultdict(lambda: deque(maxlen=20))
_RATE_WINDOW = 10.0   # seconds
_RATE_MAX = 10        # messages per window


def _rate_ok(user_id: str) -> bool:
    now = time.time()
    times = _MSG_TIMES[user_id]
    while times and now - times[0] > _RATE_WINDOW:
        times.popleft()
    if len(times) >= _RATE_MAX:
        return False
    times.append(now)
    return True


def _private_room(a: str, b: str) -> str:
    # Deterministic room name shared by exactly two users.
    return "dm:" + ":".join(sorted([a, b]))


# --------------------------------------------------------------------------
# HTTP pages
# --------------------------------------------------------------------------
@chat_bp.route("/chat")
@login_required
def global_chat():
    history = (
        db.session.query(Message)
        .filter_by(recipient_id=None)
        .order_by(Message.created_at.desc())
        .limit(50)
        .all()
    )
    history.reverse()
    sender_names = _name_map([m.sender_id for m in history])
    return render_template("chat.html", history=history, sender_names=sender_names)


@chat_bp.route("/chat/<user_id>")
@login_required
def direct_chat(user_id):
    other = db.session.get(User, user_id)
    if other is None or other.id == current_user.id:
        abort(404)
    history = (
        db.session.query(Message)
        .filter(
            db.or_(
                db.and_(Message.sender_id == current_user.id, Message.recipient_id == other.id),
                db.and_(Message.sender_id == other.id, Message.recipient_id == current_user.id),
            )
        )
        .order_by(Message.created_at.desc())
        .limit(50)
        .all()
    )
    history.reverse()
    sender_names = _name_map([m.sender_id for m in history] + [other.id, current_user.id])
    return render_template("dm.html", other=other, history=history, sender_names=sender_names)


def _name_map(ids):
    ids = list({i for i in ids if i})
    if not ids:
        return {}
    return {
        u.id: u.username
        for u in db.session.query(User).filter(User.id.in_(ids)).all()
    }


# --------------------------------------------------------------------------
# Socket.IO handlers
# --------------------------------------------------------------------------
@socketio.on("connect")
def on_connect():
    if not current_user.is_authenticated:
        # Reject anonymous sockets.
        return False
    join_room(GLOBAL_ROOM)
    # Personal room lets others deliver DMs to this user's live sessions.
    join_room("user:" + current_user.id)


@socketio.on("global_message")
def on_global_message(data):
    if not current_user.is_authenticated:
        disconnect()
        return
    if not _rate_ok(current_user.id):
        emit("error_message", {"error": "메시지를 너무 빠르게 보내고 있습니다."})
        return
    content = sanitize_text((data or {}).get("content", ""))[:MAX_MESSAGE_LEN]
    if not content:
        return

    msg = Message(sender_id=current_user.id, recipient_id=None, content=content)
    db.session.add(msg)
    db.session.commit()
    emit(
        "global_message",
        {
            "sender": current_user.username,
            "content": content,  # rendered with textContent on the client
            "ts": msg.created_at.strftime("%Y-%m-%d %H:%M"),
        },
        room=GLOBAL_ROOM,
    )


@socketio.on("private_message")
def on_private_message(data):
    if not current_user.is_authenticated:
        disconnect()
        return
    if not _rate_ok(current_user.id):
        emit("error_message", {"error": "메시지를 너무 빠르게 보내고 있습니다."})
        return
    data = data or {}
    recipient_id = str(data.get("to", ""))[:32]
    content = sanitize_text(data.get("content", ""))[:MAX_MESSAGE_LEN]
    if not content or not recipient_id:
        return

    recipient = db.session.get(User, recipient_id)
    if recipient is None or recipient.id == current_user.id:
        emit("error_message", {"error": "받는 사람을 찾을 수 없습니다."})
        return

    msg = Message(sender_id=current_user.id, recipient_id=recipient.id, content=content)
    db.session.add(msg)
    db.session.commit()

    payload = {
        "sender": current_user.username,
        "sender_id": current_user.id,
        "content": content,
        "ts": msg.created_at.strftime("%Y-%m-%d %H:%M"),
    }
    # Deliver only to the two participants' personal rooms — never broadcast.
    emit("private_message", payload, room="user:" + recipient.id)
    emit("private_message", payload, room="user:" + current_user.id)
