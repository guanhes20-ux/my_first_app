import re

import pytest
from app import create_app


def test_study_default_never_opens_existing_customer_database(tmp_path, monkeypatch):
    database = tmp_path / "rental.sqlite3"
    database.write_bytes(b"existing-private-database-do-not-open")
    monkeypatch.setattr("sqlite3.connect", lambda *a, **k: pytest.fail("Study demo opened customer database"))
    app = create_app({"TESTING": True, "DATA_DIR": str(tmp_path), "STUDY_DEMO": True, "STUDY_ADMIN_PASSWORD": ""})
    client = app.test_client()
    for path in ["/", "/demo/application", "/privacy"]:
        response = client.get(path)
        assert response.status_code == 200
        assert "Set-Cookie" not in response.headers
    assert client.get("/admin").location == "/admin/login"
    assert client.get("/admin/login").status_code == 503
    assert "rental_db" not in app.extensions
    assert database.read_bytes() == b"existing-private-database-do-not-open"


@pytest.mark.parametrize("path", ["/api/bookings", "/application/old-token",
                                      "/register", "/admin/demo-1/delete"])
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
    for path in ["/", "/demo/application"]:
        html = client.get(path).get_data(as_text=True)
        assert not re.search(r'<input(?![^>]*type="checkbox")|<textarea', html)
        assert "form-action 'none'" in client.get(path).headers["Content-Security-Policy"]
    assert 'id="study-application-link" href="/demo/application"' in client.get("/").get_data(as_text=True)
    assert client.get("/admin/report.xlsx").status_code == 404
    assert client.get("/admin/old-id/contract.docx").status_code == 404
    health = client.get("/healthz").json
    assert health["mode"] == "study_demo" and health["customer_database"] == "disabled"
    assert all("vin" not in c and "plate" not in c for c in client.get("/api/cars").json)


def test_admin_login_and_logout_only_expose_synthetic_records(monkeypatch):
    monkeypatch.setattr("sqlite3.connect", lambda *a, **k: pytest.fail("Admin opened customer database"))
    password = "test-only-admin-password-123456789"
    app = create_app({
        "TESTING": True,
        "STUDY_DEMO": True,
        "SECRET_KEY": "x" * 40,
        "STUDY_ADMIN_PASSWORD": password,
        "PUBLIC_URL": "https://example.test",
    })
    client = app.test_client()
    assert client.get("/admin?demo_account=manager").location == "/admin/login"
    login = client.get("/admin/login")
    assert 'type="password"' in login.get_data(as_text=True)
    assert "form-action 'self'" in login.headers["Content-Security-Policy"]
    cookie = login.headers["Set-Cookie"]
    for flag in ("Secure", "HttpOnly", "SameSite=Lax", "Path=/admin"):
        assert flag in cookie
    csrf = re.search(r'name="csrf" value="([^"]+)"', login.get_data(as_text=True)).group(1)
    assert client.post("/admin/login", data={"password": password}).status_code == 400
    assert client.post("/admin/login", data={"password": "wrong", "csrf": csrf}).status_code == 401
    assert client.post("/admin/login", data={"password": password, "csrf": csrf}).status_code == 303
    dashboard = client.get("/admin")
    assert dashboard.status_code == 200
    assert "Тестовый клиент № 1" in dashboard.get_data(as_text=True)
    assert client.post("/admin/logout", data={"csrf": csrf}).status_code == 400
    csrf = re.search(r'name="csrf" value="([^"]+)"', dashboard.get_data(as_text=True)).group(1)
    assert client.post("/admin/logout", data={"csrf": csrf}).status_code == 303
    assert client.get("/admin").location == "/admin/login"


def test_study_bot_does_not_process_messages():
    from bot import handle
    app = create_app({"TESTING": True, "STUDY_DEMO": True})
    handle(app, {"from": {"id": 123}, "chat": {"id": 123, "type": "private"}, "text": "/start old-id"},
           lambda *a: pytest.fail("Study demo sent Telegram message"))
