from fastapi.testclient import TestClient

from gpf.api.main import app

client = TestClient(app)


def test_home_serves_only_local_assets_and_keeps_api_docs() -> None:
    page = client.get("/")
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert "frame-ancestors 'none'" in page.headers["content-security-policy"]
    assert "script-src 'self'" in page.headers["content-security-policy"]
    assert 'lang="pt-BR"' in page.text
    assert 'href="#avaliar"' in page.text
    assert 'href="#recomendar"' in page.text
    assert client.get("/assets/gpf.js").status_code == 200
    assert client.get("/assets/gpf.css").headers["content-type"].startswith("text/css")
    assert client.get("/assets/index.html").status_code == 404
    assert client.get("/docs").status_code == 200
    assert "/" not in client.get("/openapi.json").json()["paths"]
