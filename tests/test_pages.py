import json
import re
from urllib.parse import urlsplit
from pathlib import Path
from scripts.export_pages import main, OUT

def test_public_export_has_relative_assets_and_no_private_data():
    main()
    html=(OUT/"index.html").read_text(encoding="utf-8")
    assert 'name="static-demo"' in html
    styles = [urlsplit(href) for href in re.findall(r'<link\b[^>]*href="([^"]+)"', html)]
    assert any(url.path == "./static/style.css" for url in styles)
    for url in styles:
        assert not url.scheme and not url.netloc
        assert url.path.startswith("./static/")
        assert (OUT / url.path).is_file()
    assert 'src="./static/study.js"' in html
    assert 'href="/' not in html
    assert 'src="/' not in html
    assert "{{" not in html and "{%" not in html
    cars=json.loads((OUT/"static/cars.json").read_text(encoding="utf-8"))
    assert len(cars)==6
    assert all("vin" not in car and "plate" not in car for car in cars)
    assert not list(OUT.rglob("*.sqlite*"))
    assert not list(OUT.rglob(".env"))
    assert (OUT/"privacy.html").exists()
    assert (OUT/"data-policy.html").exists()
    assert 'href="./data-policy.html"' in html
    assert 'id="study-application-link" href="./application.html"' in html
    application = (OUT/"application.html").read_text(encoding="utf-8")
    assert 'id="study-consent-read" type="checkbox"' in application
    assert 'src="./static/study.js"' in application
    assert 'href="https://voyadger.online/admin/login"' in html
    assert not (OUT/"demo.html").exists()
    assert not (OUT/"accounts.html").exists()
