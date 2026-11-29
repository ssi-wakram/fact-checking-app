from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.tools.llm import get_llm_service


def test_extract_returns_503_without_llm_or_demo(monkeypatch):
    monkeypatch.delenv("DEMO_MODE", raising=False)
    monkeypatch.setenv("DEMO_MODE", "false")
    get_settings.cache_clear()
    get_llm_service.cache_clear()

    client = TestClient(app)
    response = client.post(
        "/api/v1/extract",
        json={"text": "GDP grew 3.2% in 2024 according to the bureau."},
    )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "LLM_NOT_CONFIGURED"