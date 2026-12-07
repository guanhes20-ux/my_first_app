"""Telegram-only license sample flow; arbitrary personal data is never retained."""
from collections import OrderedDict
import copy
import hmac
import os
import re
import threading
import time

import requests
from flask import abort, jsonify, request
from railway_webhook import webhook_secret

CONSENT_VERSION = "license-samples-2026-12-06-v1"
AGREE = "Согласен на обработку данных"
DECLINE = "Не согласен"
RESTART = "Начать заново"
DELETE = "Удалить анкету"
FIELDS = (
    ("number", "Номер водительского удостоверения", "0000000000"),
    ("issued", "Дата выдачи", "01.01.2020"),
    ("expires", "Дата окончания действия", "01.01.2030"),
    ("category", "Категория", "B"),
)


def keyboard(*labels):
    return {"keyboard": [[{"text": label}] for label in labels], "resize_keyboard": True,
            "one_time_keyboard": False, "input_field_placeholder": "Выберите значение на клавиатуре"}


class LicenseSamples:
    """Store only allow-listed sample fields; sessions expire after 15 minutes."""
    ttl = 15 * 60
    capacity = 1000

    def __init__(self, public_url, cars, clock=time.monotonic):
        self.public_url = public_url
        self.cars = {car["id"]: car for car in cars}
        self.clock = clock
        self.sessions = OrderedDict()

    def _prune(self):
        cutoff = self.clock() - self.ttl
        for uid in list(self.sessions):
            if self.sessions[uid]["updated"] < cutoff:
                del self.sessions[uid]

    def _prompt(self, session):
        phase = session["phase"]
        if phase == "consent":
            return ("Анкета водительского удостоверения.\n"
                    + "Политика обработки персональных данных: " + self.public_url + "/data-policy\n"
                    + "Согласие на обработку данных: " + self.public_url + "/privacy\n"
                    "Нажимая «" + AGREE + "», вы подтверждаете отдельное согласие на обработку сведений этой анкеты. "
                    "Доступны только готовые образцы. Не отправляйте свои документы и фотографии.",
                    keyboard(AGREE, DECLINE))
        if phase == "done":
            data = session["license"]
            context = session.get("selection")
            car_line = ("\nАвтомобиль: " + self.cars[context[0]]["name"] + ", период: " + str(context[1]) + " сут.") if context else ""
            return ("Образец анкеты готов." + car_line + "\nНомер: " + data["number"]
                    + "\nВыдано: " + data["issued"] + "\nДействует до: " + data["expires"]
                    + "\nКатегория: " + data["category"]
                    + "\nБронирование не создано, проверка действительности документа не выполнялась. "
                    "Сеанс доступен 15 минут бездействия. Для удаления его значений нажмите «Удалить анкету».",
                    keyboard(RESTART, DELETE))
        _, label, sample = FIELDS[phase]
        return (label + ". Выберите готовое значение: " + sample
                + ". Произвольный ввод и загрузка документов недоступны.", keyboard(sample, DELETE))

    def handle(self, message, send):
        uid = message.get("from", {}).get("id")
        chat = message.get("chat", {})
        if type(uid) is not int or uid <= 0 or chat.get("type") != "private" or chat.get("id") != uid:
            return
        self._prune()
        text = message.get("text", "")
        if not isinstance(text, str):
            text = ""
        # Never copy untrusted free text, contact cards or document metadata into state.
        if text in ("/delete", "/cancel", DELETE, DECLINE):
            send(uid, "Анкета закрыта, её данные удалены из памяти бота. Сообщения в чате удаляются отдельно средствами Telegram.",
                 keyboard(RESTART))
            self.sessions.pop(uid, None)
            return
        start = text == RESTART or text == "/start" or text.startswith("/start ")
        old = self.sessions.get(uid)
        if start:
            selection = None
            match = re.fullmatch(r"/start rent_([a-z0-9]+)_(1|3|7)", text)
            if match and match[1] in self.cars:
                selection = (match[1], int(match[2]))
            new = {"phase": "consent", "license": {}, "selection": selection}
        elif not old:
            send(uid, "Чтобы открыть анкету водительского удостоверения, нажмите «Начать заново». "
                 "Не отправляйте документы и фотографии.", keyboard(RESTART))
            return
        else:
            new = copy.deepcopy(old)
            phase = new["phase"]
            if phase == "consent":
                if text == AGREE:
                    new.update(phase=0, consent_version=CONSENT_VERSION)
            elif isinstance(phase, int):
                key, _, sample = FIELDS[phase]
                if text == sample:
                    new["license"][key] = sample
                    new["phase"] = phase + 1 if phase + 1 < len(FIELDS) else "done"
        outgoing, markup = self._prompt(new)
        send(uid, outgoing, markup)
        # Failed delivery must not advance the form; retry can repeat the same step.
        new["updated"] = self.clock()
        self.sessions[uid] = new
        self.sessions.move_to_end(uid)
        while len(self.sessions) > self.capacity:
            self.sessions.popitem(last=False)


def register_license_bot(app, cars):
    wizard = LicenseSamples(app.config["PUBLIC_URL"], cars)
    app.extensions["license_samples"] = wizard
    lock = threading.Lock()
    last_update = -1

    @app.post("/telegram/webhook", endpoint="catalog_telegram_webhook")
    def webhook():
        nonlocal last_update
        secret = app.config.get("SECRET_KEY")
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        if not secret or not token:
            abort(503)
        supplied = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(supplied, webhook_secret(secret)):
            abort(403)
        update = request.get_json(silent=True)
        if not isinstance(update, dict) or type(update.get("update_id")) is not int:
            abort(400)
        message = update.get("message", {})
        if not isinstance(message, dict):
            abort(400)

        def send(uid, text, markup):
            response = requests.post("https://api.telegram.org/bot" + token + "/sendMessage",
                                     json={"chat_id": uid, "text": text, "reply_markup": markup}, timeout=10)
            response.raise_for_status()
            if not response.json().get("ok"):
                raise RuntimeError("Telegram delivery failed")

        with lock:
            if update["update_id"] <= last_update:
                return jsonify(ok=True)
            try:
                wizard.handle(message, send)
            except (requests.RequestException, RuntimeError):
                app.logger.warning("Telegram response unavailable; retry pending")
                return jsonify(ok=False), 503
            last_update = update["update_id"]
        return jsonify(ok=True)
