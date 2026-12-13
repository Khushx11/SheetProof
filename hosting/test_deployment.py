from fastapi.testclient import TestClient
from hosting.app import app, smoke_check

def test_shared_urls():
    with TestClient(app,base_url="https://testserver") as client:
        for path in ("/", "/style.css", "/app.js", "/api/example"):
            base = client.get(path)
            tagged = client.get(path+"?utm_source=portfolio&v=5")
            assert tagged.status_code == base.status_code == 200
            assert base.content == tagged.content
        assert "Hosted demo" in client.get("/").text
        assert smoke_check() == dict(rows=6,approved=3,csv=200,export=200)

if __name__ == "__main__":
    test_shared_urls()
