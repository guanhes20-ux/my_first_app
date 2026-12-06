from pathlib import Path
import pytest
from app import create_app
from study_demo import NOTICE


def test_study_default_never_opens_existing_customer_database(tmp_path, monkeypatch):
    database = tmp_path / "rental.sqlite3"
    database.write_bytes(b"existing-private-database-do-not-open")
    monkeypatch.setattr("sqlite3.connect", lambda *a, **k: pytest.fail("Study demo opened customer database"))
    app = create_app({"TESTING": True, "DATA_DIR": str(tmp_path), "STUDY_DEMO": True})
    client = app.test_client()
    for path in ["/", "/demo/application", "/admin/login", "/admin", "/privacy"]:
        response = client.get(path)
        assert response.status_code == 200
        assert NOTICE in response.get_data(as_text=True)
        assert "Set-Cookie" not in response.headers
    assert "Тестовый клиент № 1" in client.get("/admin").get_data(as_text=True)
    assert "existing-private" not in client.get("/admin").get_data(as_text=True)
    assert "rental_db" not in app.extensions
    assert database.read_bytes() == b"existing-private-database-do-not-open"


@pytest.mark.parametrize("path", ["/api/bookings", "/application/old-token", "/admin/login",
                                      "/register", "/admin/demo-1/delete", "/telegram/webhook"])
def test_old_submission_paths_reject_without_parsing_body(path, monkeypatch):
    from flask import Request
    monkeypatch.setattr(Request, "get_json", lambda *a, **k: pytest.fail("Parsed request body"))
    app = create_app({"TESTING": True, "STUDY_DEMO": True})
    response = app.test_client().post(path, json={"name": "sentinel-private-value"})
    assert response.status_code == 410
    assert b"sentinel-private-value" not in response.data
    assert "Set-Cookie" not in response.headers


def test_only_fixed_choices_and_no_legacy_exports():
    app = create_app({"TESTING": True, "STUDY_DEMO": True})
    client = app.test_client()
    assert client.get("/application/old-token").location == "/demo/application"
    for path in ["/", "/demo/application", "/admin/login"]:
        html = client.get(path).get_data(as_text=True)
        assert "<input" not in html and "<textarea" not in html
        assert "t.me/" not in html
        assert "form-action 'none'" in client.get(path).headers["Content-Security-Policy"]
    assert client.get("/admin/report.xlsx").status_code == 404
    assert client.get("/admin/old-id/contract.docx").status_code == 404
    health = client.get("/healthz").json
    assert health["mode"] == "study_demo" and health["customer_database"] == "disabled"
    assert all("vin" not in c and "plate" not in c for c in client.get("/api/cars").json)


def test_study_bot_does_not_process_messages():
    from bot import handle
    app = create_app({"TESTING": True, "STUDY_DEMO": True})
    handle(app, {"from": {"id": 123}, "chat": {"id": 123, "type": "private"}, "text": "/start old-id"},
           lambda *a: pytest.fail("Study demo sent Telegram message"))
