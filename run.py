"""Development / production entry point.

Run with:  python run.py
Behind ngrok:  ngrok http 5000
"""
import os

from dotenv import load_dotenv

load_dotenv()  # read configuration from a local .env file if present

from app import create_app
from app.extensions import socketio

app = create_app(os.environ.get("FLASK_ENV", "development"))

if __name__ == "__main__":
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    # allow_unsafe_werkzeug is required to run the Socket.IO dev server; in
    # production run behind gunicorn (see README) instead.
    socketio.run(app, host=host, port=port, allow_unsafe_werkzeug=True)
