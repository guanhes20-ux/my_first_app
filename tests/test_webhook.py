import pytest
from cryptography.fernet import Fernet
from app import create_app
from railway_webhook import webhook_secret


@pytest.fixture()
def webapp(tmp_path, monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-only")
    return create_app({"TESTING": True, "STUDY_DEMO": False, "SECRET_KEY": "x" * 40,
                       "DATA_KEY": Fernet.generate_key(), "ADMIN_PASSWORD": "test-password-123456789",
                       "DATA_DIR": str(tmp_path), "DEMO_MODE": True})


def test_rejects_unauthenticated_messages(webapp):
    assert webapp.test_client().post("/telegram/webhook", json={"update_id": 1}).status_code == 403


def test_authenticated_delivery_is_idempotent(webapp, monkeypatch):
    calls = []
    monkeypatch.setattr("bot.handle", lambda app, message, send: calls.append(message))
    headers = {"X-Telegram-Bot-Api-Secret-Token": webhook_secret(webapp.config["SECRET_KEY"])}
    client = webapp.test_client()
    payload = {"update_id": 3, "message": {"text": "/status"}}
    assert client.post("/telegram/webhook", json=payload, headers=headers).status_code == 200
    assert client.post("/telegram/webhook", json=payload, headers=headers).status_code == 200
    assert len(calls) == 1


def test_delivery_failure_can_be_retried(webapp, monkeypatch):
    def fail(*args):
        raise RuntimeError("private API URL must not be logged")
    monkeypatch.setattr("bot.handle", fail)
    headers = {"X-Telegram-Bot-Api-Secret-Token": webhook_secret(webapp.config["SECRET_KEY"])}
    client = webapp.test_client()
    payload = {"update_id": 4, "message": {"text": "/status"}}
    assert client.post("/telegram/webhook", json=payload, headers=headers).status_code == 503
    calls = []
    monkeypatch.setattr("bot.handle", lambda *args: calls.append(True))
    assert client.post("/telegram/webhook", json=payload, headers=headers).status_code == 200
    assert calls == [True]


def test_health_checks_database(webapp):
    assert webapp.test_client().get("/healthz").json["status"] == "ok"
