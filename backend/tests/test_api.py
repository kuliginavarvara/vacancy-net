"""pytest -q   (нужны fastapi и httpx). Модель не нужна: predict подменяется заглушкой."""
from fastapi.testclient import TestClient

from backend.main import app
from backend import predict as nlp

client = TestClient(app)


def _stub(text):
    return {"entities": [{"text": "Python", "type": "skill", "start": 0, "end": 6, "score": 0.9, "norm": "python"}],
            "min_experience_years": None}


def test_ok(monkeypatch):
    monkeypatch.setattr(nlp, "predict", _stub)
    r = client.post("/extract", json={"text": "Python и опыт работы в DS"})
    assert r.status_code == 200 and r.json()["entities"][0]["norm"] == "python"


def test_empty():
    r = client.post("/extract", json={"text": "   "})
    assert r.status_code == 400 and r.json()["error"] == "empty_text"


def test_only_punctuation():
    assert client.post("/extract", json={"text": "!!! ... ???"}).json()["error"] == "empty_text"


def test_too_long():
    r = client.post("/extract", json={"text": "а" * 10001})
    assert r.status_code == 400 and r.json()["error"] == "text_too_long"


def test_other_language():
    r = client.post("/extract", json={"text": "We are looking for a data scientist"})
    assert r.json()["error"] == "unsupported_language"


def test_bad_json():
    assert client.post("/extract", json={"txt": "привет"}).json()["error"] == "invalid_request"


def test_model_down(monkeypatch):
    def boom(text):
        raise nlp.ModelUnavailable("no model")
    monkeypatch.setattr(nlp, "predict", boom)
    r = client.post("/extract", json={"text": "Нужен аналитик"})
    assert r.status_code == 503 and r.json()["error"] == "model_unavailable"
