"""Authenticated Telegram delivery in the same service/database as the website."""
import hashlib
import hmac
import os
import threading

import requests
from flask import abort, jsonify, request


def webhook_secret(app_secret):
    return hmac.new(str(app_secret).encode(), b"renta-telegram-webhook-v1", hashlib.sha256).hexdigest()


def register_webhook(app):
    lock = threading.Lock()

    @app.get("/healthz")
    def health():
        from contextlib import closing
        with closing(app.extensions["rental_db"]()) as conn:
            conn.execute("SELECT 1").fetchone()
        return jsonify(status="ok", storage_persistent=os.path.ismount(app.config["DATA_DIR"]))

    @app.post("/telegram/webhook")
    def telegram_webhook():
        expected = webhook_secret(app.config["SECRET_KEY"])
        supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(supplied, expected):
            abort(403)
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        if not token:
            abort(503)
        update = request.get_json(silent=True)
        if not isinstance(update, dict) or type(update.get("update_id")) is not int:
            abort(400)
        message = update.get("message", {})
        if not isinstance(message, dict):
            abort(400)

        def send(uid, text, markup=None):
            payload = {"chat_id": uid, "text": text}
            if markup:
                payload["reply_markup"] = markup
            response = requests.post("https://api.telegram.org/bot" + token + "/sendMessage",
                                     json=payload, timeout=10)
            response.raise_for_status()
            if not response.json().get("ok"):
                raise RuntimeError("Telegram delivery failed")

        # Railway uses one web worker; max_connections=1 is also set at Telegram.
        with lock:
            from contextlib import closing
            db = app.extensions["rental_db"]
            with closing(db()) as conn:
                row = conn.execute("SELECT value FROM bot_state WHERE key='webhook_offset'").fetchone()
            if row and update["update_id"] < int(row["value"]):
                return jsonify(ok=True)
            try:
                from bot import handle
                handle(app, message, send)
            except (requests.RequestException, RuntimeError, ValueError):
                # Exception strings can contain the Telegram token in the request URL.
                app.logger.warning("Telegram delivery failed; update will be retried")
                return jsonify(ok=False), 503
            with closing(db()) as conn, conn:
                conn.execute("INSERT OR REPLACE INTO bot_state VALUES ('webhook_offset',?)",
                             (str(update["update_id"] + 1),))
        return jsonify(ok=True)
