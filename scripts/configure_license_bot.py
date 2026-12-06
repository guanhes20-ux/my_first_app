"""Verify the deployed sample handler, then reconnect the existing Telegram bot."""
from pathlib import Path
import hashlib
import hmac
import json
import re
import requests
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
TARGET = "https://voyadger.online"
OLD_TARGET = "https://myfirstapp-production-2c63578b.up.railway.app"


def main():
    values = dotenv_values(ROOT / ".env")
    health = requests.get(TARGET + "/healthz", timeout=20)
    health.raise_for_status()
    if health.json().get("license_form") != "samples_only":
        raise RuntimeError("New license sample handler is not ready")
    secret = hmac.new(values["APP_SECRET"].encode(), b"renta-telegram-webhook-v1", hashlib.sha256).hexdigest()
    probe = requests.post(TARGET + "/telegram/webhook", json={},
                          headers={"X-Telegram-Bot-Api-Secret-Token": secret}, timeout=20)
    if probe.status_code != 400:
        raise RuntimeError("Authenticated sample handler verification failed")
    if requests.post(TARGET + "/telegram/webhook", json={}, timeout=20).status_code != 403:
        raise RuntimeError("Unauthenticated webhook request was not rejected")
    api = "https://api.telegram.org/bot" + values["TELEGRAM_BOT_TOKEN"] + "/"

    def call(method, payload=None):
        response = requests.post(api + method, json=payload or {}, timeout=25)
        response.raise_for_status()
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError("Telegram API operation failed")
        return data["result"]

    if call("getMe").get("username") != "Renta_Car_777_bot":
        raise RuntimeError("Unexpected bot identity; no settings changed")
    previous = call("getWebhookInfo")
    expected_urls = ("", TARGET + "/telegram/webhook", OLD_TARGET + "/telegram/webhook")
    if previous.get("url", "") not in expected_urls:
        raise RuntimeError("Unexpected existing webhook; no settings changed")
    call("setWebhook", {"url": TARGET + "/telegram/webhook", "secret_token": secret,
                        "allowed_updates": ["message"], "max_connections": 1,
                        "drop_pending_updates": False})
    for getter, setter, field, replacement in (
        ("getMyDescription", "setMyDescription", "description",
         "Рента: каталог автомобилей и анкета водительского удостоверения. "
         "В анкете доступны только готовые образцы. Не отправляйте настоящие документы и фотографии."),
        ("getMyShortDescription", "setMyShortDescription", "short_description",
         "Рента: каталог автомобилей и анкета водительского удостоверения."),
    ):
        current = call(getter).get(field, "")
        if not current or re.search(r"учеб|демонстр|educational|study project", current, re.I):
            call(setter, {field: replacement})
    call("setMyCommands", {"commands": [
        {"command": "start", "description": "Открыть анкету водительского удостоверения"},
        {"command": "status", "description": "Посмотреть состояние анкеты"},
        {"command": "cancel", "description": "Закрыть анкету"},
        {"command": "delete", "description": "Удалить значения анкеты"},
    ]})
    final = call("getWebhookInfo")
    if final.get("url") != TARGET + "/telegram/webhook":
        raise RuntimeError("Webhook target verification failed")
    print(json.dumps({"bot": "Renta_Car_777_bot", "webhook": "connected", "intake": "fixed_license_samples_only",
                      "pending_updates": final.get("pending_update_count", 0)}))


if __name__ == "__main__":
    try:
        main()
    except (requests.RequestException, ValueError):
        raise SystemExit("Telegram/network operation failed (secret URL suppressed)") from None
