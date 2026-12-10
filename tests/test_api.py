from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["service"] == "CodeGateSeek"


def test_models_endpoint_requires_configured_provider_key_in_production(monkeypatch):
    import app.main as module

    monkeypatch.setattr(module, "APP_ENV", "production")
    monkeypatch.setattr(module, "SERVICE_API_KEY", "")
    response = client.get("/v1/models")
    assert response.status_code == 503


def test_chat_rejects_streaming(monkeypatch):
    import app.main as module

    monkeypatch.setattr(module, "APP_ENV", "development")
    monkeypatch.setattr(module, "SERVICE_API_KEY", "")
    monkeypatch.setattr(module, "HF_TOKEN", "test-token")
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "codegateseek",
            "messages": [{"role": "user", "content": "hello"}],
            "stream": True,
        },
    )
    assert response.status_code == 400
