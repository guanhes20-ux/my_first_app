"""Read-only catalog and a protected dashboard of synthetic records."""
from collections import deque
from datetime import timedelta
import hmac
import json
import os
from pathlib import Path
import secrets
from threading import Lock
from time import monotonic

from flask import Flask, abort, jsonify, redirect, render_template, request, session, url_for

NOTICE = "Документы и платежи через сайт не принимаются. Анкета заполняется в Telegram"
PROFILES = (
    {"id": "demo-1", "name": "Тестовый клиент № 1", "document": "ОБРАЗЕЦ-ДОКУМЕНТА-001", "address": "Вымышленный город, Примерная улица, дом 1"},
    {"id": "demo-2", "name": "Тестовый клиент № 2", "document": "ОБРАЗЕЦ-ДОКУМЕНТА-002", "address": "Вымышленный город, Примерная улица, дом 2"},
    {"id": "demo-3", "name": "Тестовый клиент № 3", "document": "ОБРАЗЕЦ-ДОКУМЕНТА-003", "address": "Вымышленный город, Примерная улица, дом 3"},
)


def create_study_app(config, cars):
    app = Flask(__name__)
    app.config["STUDY_ADMIN_PASSWORD"] = os.environ.get("STUDY_ADMIN_PASSWORD", "")
    if config:
        app.config.update(config)
    app.config.setdefault("PUBLIC_URL", os.environ.get("PUBLIC_URL", "https://voyadger.online").rstrip("/"))
    app.config["SECRET_KEY"] = app.config.get("SECRET_KEY") or os.environ.get("APP_SECRET")
    app.config.update(STUDY_DEMO=True, MAX_CONTENT_LENGTH=32768)
    app.config.update(
        SESSION_COOKIE_NAME="renta_admin",
        SESSION_COOKIE_PATH="/admin",
        SESSION_COOKIE_SECURE=app.config["PUBLIC_URL"].startswith("https://"),
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
        SESSION_REFRESH_EACH_REQUEST=False,
    )
    password = app.config["STUDY_ADMIN_PASSWORD"].encode("utf-8")
    secret = app.config["SECRET_KEY"]
    admin_session = None
    if secret and len(secret) >= 32 and len(password) >= 24:
        key = secret.encode("utf-8") if isinstance(secret, str) else secret
        admin_session = hmac.digest(key, b"renta-admin:" + password, "sha256").hex()
    failed_logins = deque()
    login_lock = Lock()
    public_cars = [{k: v for k, v in car.items() if k not in ("plate", "vin")} for car in cars]
    # Only explicitly approved public owner details belong in this file.
    owner_path = Path(__file__).parent / "site_owner.json"
    owner = json.loads(owner_path.read_text(encoding="utf-8")) if owner_path.exists() else {}
    if not all(isinstance(owner.get(key), str) and owner[key].strip() for key in ("name", "location", "address", "email")):
        owner = None

    @app.context_processor
    def study_context():
        return {"study_notice": NOTICE, "profiles": PROFILES, "public_cars": public_cars, "site_owner": owner,
                "bot_url": "https://t.me/Renta_Car_777_bot"}

    @app.before_request
    def reject_submissions():
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.endpoint not in (
            "accounts", "logout", "catalog_telegram_webhook"
        ):
            return jsonify(error="Приём заявок и персональных данных через сайт недоступен.", mode="study_demo"), 410

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        form_action = "'self'" if admin_session and request.endpoint in ("accounts", "dashboard") else "'none'"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
            f"connect-src 'none'; form-action {form_action}; frame-ancestors 'none'; base-uri 'none'"
        )
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Renta-Mode"] = "study-demo"
        return response

    @app.get("/")
    def index():
        return render_template("study_index.html")

    @app.get("/api/cars")
    def catalog():
        return jsonify(public_cars)

    @app.get("/demo/application")
    def application():
        return render_template("study_application.html")

    @app.get("/application/<path:token>")
    def retired_application(token):
        return redirect("/demo/application")

    def signed_in():
        return admin_session is not None and hmac.compare_digest(session.get("admin", ""), admin_session)

    def require_csrf():
        expected = session.get("csrf")
        if not expected or not hmac.compare_digest(expected.encode(), request.form.get("csrf", "").encode()):
            abort(400)

    @app.route("/admin/login", methods=["GET", "POST"])
    def accounts():
        if admin_session is None:
            return render_template("study_accounts.html", available=False), 503
        if signed_in():
            return redirect(url_for("dashboard"))
        if request.method != "POST":
            session.setdefault("csrf", secrets.token_urlsafe(24))
            return render_template("study_accounts.html", available=True)

        require_csrf()
        with login_lock:
            now = monotonic()
            while failed_logins and failed_logins[0] <= now - 600:
                failed_logins.popleft()
            if len(failed_logins) >= 10:
                return render_template("study_accounts.html", available=True,
                                       error="Слишком много попыток. Попробуйте позже."), 429
            if not hmac.compare_digest(request.form.get("password", "").encode("utf-8"), password):
                failed_logins.append(now)
                return render_template("study_accounts.html", available=True, error="Неверный пароль."), 401

        session.clear()
        session.update(admin=admin_session, csrf=secrets.token_urlsafe(24))
        session.permanent = True
        return redirect(url_for("dashboard"), code=303)

    @app.post("/admin/logout")
    def logout():
        if signed_in():
            require_csrf()
            session.clear()
        return redirect(url_for("accounts"), code=303)

    @app.get("/admin")
    def dashboard():
        if not signed_in():
            return redirect(url_for("accounts"))
        records = [dict(profile=profile, car=public_cars[i], days=i + 1,
                        total=public_cars[i]["price"] * (i + 1), status=("На проверке", "Подтверждена", "Завершена")[i])
                   for i, profile in enumerate(PROFILES)]
        return render_template("study_admin.html", records=records)

    @app.get("/privacy")
    def consent():
        return render_template("study_consent.html")

    @app.get("/data-policy")
    def data_policy():
        return render_template("study_data_policy.html")

    @app.get("/about")
    def information():
        return render_template("study_information.html")

    @app.get("/healthz")
    def health():
        return jsonify(status="ok", mode="study_demo", customer_database="disabled", license_form="samples_only")

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(413)
    def unavailable(error):
        return render_template("study_information.html"), error.code

    from telegram_license import register_license_bot
    register_license_bot(app, cars)
    return app
