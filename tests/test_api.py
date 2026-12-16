from fastapi.testclient import TestClient
from copilot.server import app
c = TestClient(app)

def test_api(fresh):
    assert c.get("/").status_code == 200 and len(c.get("/api/users").json()) >= 10
    r = c.post("/api/ask", json={"question": "Show a heatmap of 2026 spills by geographic area and month.", "user": "U-401"}).json()
    assert r["visual"]["type"] == "heatmap" and r["citations"]
    assert c.get("/api/healthz").json()["ok"]


def test_vision_rejects_oversized_upload_before_calling_the_model(monkeypatch):
    from copilot import gemma, server
    called = []
    monkeypatch.setattr(gemma, "describe_image", lambda *a, **k: called.append(a) or {"ok": True})
    big = b"\xff" * (server.MAX_IMAGE_BYTES + 10)
    r = c.post("/api/vision", files={"file": ("big.jpg", big, "image/jpeg")}).json()
    assert r == {"ok": False, "reason": "image too large (max 6 MB)"}
    assert called == []
    ok = c.post("/api/vision", files={"file": ("small.jpg", b"\xff\xd8\xff", "image/jpeg")}).json()
    assert ok["ok"] is True and len(called) == 1


def test_missing_sample_is_404_not_500():
    r = TestClient(app, raise_server_exceptions=False).get("/samples/does-not-exist.jpg")
    assert r.status_code == 404
    assert c.get("/samples/inspection-WELL-0151.jpg").status_code == 200


def test_model_failures_do_not_expose_exception_details(monkeypatch):
    from copilot import gemma
    def unavailable(*args, **kwargs):
        raise RuntimeError('internal provider details')
    monkeypatch.setattr(gemma, 'phrase', unavailable)
    monkeypatch.setattr(gemma, 'describe_image', unavailable)
    for response in [c.post('/api/phrase', json={'question': 'hi', 'text': 'hi'}),
                     c.post('/api/vision', files={'file': ('small.jpg', b'img', 'image/jpeg')})]:
        assert response.json() == {'ok': False, 'reason': 'The model service is unavailable. Please try again.'}


def test_sample_symlinks_are_not_served(monkeypatch, tmp_path):
    from copilot import server
    samples = tmp_path / 'samples'
    samples.mkdir()
    outside = tmp_path / 'private.txt'
    outside.write_text('private fixture')
    (samples / 'linked.txt').symlink_to(outside)
    monkeypatch.setattr(server, 'WEB', str(tmp_path))
    assert c.get('/samples/linked.txt').status_code == 404
