import json
import pytest
from app import create_app, CARS
from railway_webhook import webhook_secret
from telegram_license import LicenseSamples, AGREE, DECLINE, FIELDS, RESTART


def message(text, uid=123):
    return {"from": {"id": uid}, "chat": {"id": uid, "type": "private"}, "text": text}


def test_consent_then_allowlisted_license_only():
    wizard = LicenseSamples("https://example.test", CARS)
    sent = []
    send = lambda *args: sent.append(args)
    wizard.handle(message("/start rent_rio_3"), send)
    assert wizard.sessions[123]["phase"] == "consent"
    assert "https://example.test/data-policy" in sent[-1][1]
    assert "https://example.test/privacy" in sent[-1][1]
    assert "number" not in wizard.sessions[123]["license"]
    wizard.handle(message(FIELDS[0][2]), send)
    assert wizard.sessions[123]["phase"] == "consent"
    wizard.handle(message(AGREE), send)
    # Even a plausible real license number must never enter the sample state.
    wizard.handle(message("1234567890"), send)
    assert wizard.sessions[123]["phase"] == 0
    assert "1234567890" not in json.dumps(wizard.sessions)
    for _, _, sample in FIELDS:
        wizard.handle(message(sample), send)
    assert wizard.sessions[123]["phase"] == "done"
    assert wizard.sessions[123]["license"] == {key: sample for key, _, sample in FIELDS}
    assert wizard.sessions[123]["selection"] == ("rio", 3)
    assert "Kia Rio" in sent[-1][1]
    assert all("учеб" not in text.lower() for _, text, _ in sent)
    wizard.handle(message("/delete"), send)
    assert 123 not in wizard.sessions


def test_decline_group_media_and_session_expiry():
    clock = [0]
    wizard = LicenseSamples("https://example.test", CARS, clock=lambda: clock[0])
    sent = []
    send = lambda *args: sent.append(args)
    group = message("/start")
    group["chat"]["type"] = "group"
    wizard.handle(group, send)
    assert not sent and not wizard.sessions
    wizard.handle(message("/start"), send)
    wizard.handle(message(DECLINE), send)
    assert not wizard.sessions
    wizard.handle(message(RESTART), send)
    wizard.handle(message(AGREE), send)
    photo = message("")
    photo["photo"] = [{"file_id": "do-not-fetch"}]
    wizard.handle(photo, send)
    assert "do-not-fetch" not in json.dumps(wizard.sessions)
    clock[0] = 901
    wizard.handle(message("/status"), send)
    assert not wizard.sessions


def test_failed_send_does_not_advance():
    wizard = LicenseSamples("https://example.test", CARS)
    wizard.handle(message("/start"), lambda *a: None)
    def fail(*args):
        raise RuntimeError("delivery unavailable")
    with pytest.raises(RuntimeError):
        wizard.handle(message(AGREE), fail)
    assert wizard.sessions[123]["phase"] == "consent"


def test_only_consent_page_mentions_education_and_owner_is_explicit_example():
    app = create_app({"TESTING": True, "STUDY_DEMO": True, "STUDY_ADMIN_PASSWORD": ""})
    client = app.test_client()
    consent = client.get("/privacy").get_data(as_text=True)
    assert "Это учебный проект" in consent
    policy = client.get("/data-policy").get_data(as_text=True)
    assert "<h1>Политика обработки персональных данных</h1>" in policy
    application = client.get("/demo/application").get_data(as_text=True)
    assert application.index('href="/data-policy"') < application.index('id="study-open-telegram"')
    assert application.index('href="/privacy"') < application.index('id="study-consent-read"')
    assert 'id="study-consent-read" type="checkbox" autocomplete="off"' in application
    assert 'data-bot-url="https://t.me/Renta_Car_777_bot" disabled' in application
    assert 'href="https://t.me/' not in application
    for path in ["/", "/about", "/data-policy", "/demo/application", "/admin/login", "/not-found"]:
        response = client.get(path)
        html = response.get_data(as_text=True)
        assert "учеб" not in html.lower()
        assert "Пример реквизитов" in html
        assert "mailto:owner@example.invalid" not in html
        if path != "/demo/application":
            assert "<input" not in html and "<textarea" not in html


def test_catalog_webhook_authentication_and_duplicate_delivery(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-only")
    app = create_app({"TESTING": True, "STUDY_DEMO": True, "SECRET_KEY": "x" * 40,
                      "PUBLIC_URL": "https://example.test"})
    sent = []
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {"ok": True}
    def fake_post(url, json, timeout):
        sent.append(json)
        return Response()
    monkeypatch.setattr("telegram_license.requests.post", fake_post)
    client = app.test_client()
    data = {"update_id": 4, "message": message("/start")}
    assert client.post("/telegram/webhook", json=data).status_code == 403
    headers = {"X-Telegram-Bot-Api-Secret-Token": webhook_secret("x" * 40)}
    assert client.post("/telegram/webhook", json={}, headers=headers).status_code == 400
    assert client.post("/telegram/webhook", json=data, headers=headers).status_code == 200
    assert client.post("/telegram/webhook", json=data, headers=headers).status_code == 200
    assert len(sent) == 1
    assert "rental_db" not in app.extensions
