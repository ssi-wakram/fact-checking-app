import pytest

from app.config import get_settings
from app.tools.llm import get_llm_service
from app.tools.tavily import get_tavily_client


@pytest.fixture(autouse=True)
def reset_settings_cache(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.delenv("LITELLM_API_KEY", raising=False)
    monkeypatch.delenv("LITELLM_BASE_URL", raising=False)
    monkeypatch.delenv("LITELLM_MODEL", raising=False)
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    get_settings.cache_clear()
    get_llm_service.cache_clear()
    get_tavily_client.cache_clear()
    yield
    get_settings.cache_clear()
    get_llm_service.cache_clear()
    get_tavily_client.cache_clear()