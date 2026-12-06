"""Read-only teaching site: no customer database, sessions or submission routes."""
import json
import os
from pathlib import Path
from flask import Flask, jsonify, redirect, render_template, request

NOTICE = "Документы и платежи через сайт не принимаются. Анкета заполняется в Telegram"
PROFILES = (
    {"id": "demo-1", "name": "Тестовый клиент № 1", "document": "ОБРАЗЕЦ-ДОКУМЕНТА-001", "address": "Вымышленный город, Примерная улица, дом 1"},
    {"id": "demo-2", "name": "Тестовый клиент № 2", "document": "ОБРАЗЕЦ-ДОКУМЕНТА-002", "address": "Вымышленный город, Примерная улица, дом 2"},
    {"id": "demo-3", "name": "Тестовый клиент № 3", "document": "ОБРАЗЕЦ-ДОКУМЕНТА-003", "address": "Вымышленный город, Примерная улица, дом 3"},
)


def create_study_app(config, cars):
    app = Flask(__name__)
    if config:
        app.config.update(config)
    app.config.setdefault("PUBLIC_URL", os.environ.get("PUBLIC_URL", "https://voyadger.online").rstrip("/"))
    app.config["SECRET_KEY"] = app.config.get("SECRET_KEY") or os.environ.get("APP_SECRET")
    app.config.update(STUDY_DEMO=True, MAX_CONTENT_LENGTH=32768)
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
        # Reject before reading form/JSON bodies, including old API and bot URLs.
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.endpoint != "catalog_telegram_webhook":
            return jsonify(error="Приём заявок и персональных данных через сайт недоступен.", mode="study_demo"), 410

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'none'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'"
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

    @app.get("/admin/login")
    def accounts():
        return render_template("study_accounts.html")

    @app.get("/admin")
    def dashboard():
        records = [dict(profile=profile, car=public_cars[i], days=i + 1,
                        total=public_cars[i]["price"] * (i + 1), status=("На проверке", "Подтверждена", "Завершена")[i])
                   for i, profile in enumerate(PROFILES)]
        return render_template("study_admin.html", records=records)

    @app.get("/privacy")
    def consent():
        return render_template("study_consent.html")

    @app.get("/about")
    def information():
        return render_template("study_information.html")

    @app.get("/healthz")
    def health():
        return jsonify(status="ok", mode="study_demo", customer_database="disabled", license_form="samples_only")

    @app.errorhandler(404)
    @app.errorhandler(405)
    @app.errorhandler(413)
    def unavailable(error):
        return render_template("study_information.html"), error.code

    from telegram_license import register_license_bot
    register_license_bot(app, cars)
    return app
