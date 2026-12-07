"""Build the same synthetic, read-only study site for GitHub Pages."""
import json
import shutil
from pathlib import Path
from app import create_app, CARS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"


def static_links(html):
    return (html.replace('href="/#', 'href="./#')
        .replace('href="/"', 'href="./"')
        .replace('href="/privacy"', 'href="./privacy.html"')
        .replace('href="/data-policy"', 'href="./data-policy.html"')
        .replace('href="/about"', 'href="./about.html"')
        .replace('href="/demo/application"', 'href="./application.html"')
        .replace('href="/admin/login"', 'href="https://voyadger.online/admin/login"')
        .replace('href="/static/', 'href="./static/')
        .replace('src="/static/', 'src="./static/'))


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT / "static")
    public_cars = [{k:v for k,v in c.items() if k not in ("plate", "vin")} for c in CARS]
    (OUT / "static" / "cars.json").write_text(json.dumps(public_cars, ensure_ascii=False), encoding="utf-8")
    app = create_app({"TESTING": True, "STUDY_DEMO": True})
    client = app.test_client()
    for path, filename in [("/", "index.html"), ("/privacy", "privacy.html"), ("/data-policy", "data-policy.html"),
                           ("/about", "about.html"),
                           ("/demo/application", "application.html")]:
        response = client.get(path)
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        html = html.replace("</head>", '<meta name="static-demo" content="true"></head>')
        (OUT / filename).write_text(static_links(html), encoding="utf-8")
    (OUT / ".nojekyll").touch()
    assert not list(OUT.rglob("*.sqlite*"))
    assert not list(OUT.rglob(".env"))
    print("Read-only catalog exported to dist/. The admin panel is hosted separately.")


if __name__ == "__main__":
    main()
