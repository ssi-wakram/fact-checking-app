import pytest

from app.config import Settings, get_settings
from app.tools.tavily import TavilySearchClient


@pytest.mark.asyncio
async def test_search_works_without_tavily_key_or_demo_mode(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    get_settings.cache_clear()
    settings = get_settings()

    client = TavilySearchClient(settings)
    client.reset_budget()
    assert not client.uses_remote_api()
    hits = await client.search("renewable electricity statistics")
    assert hits
    assert all(h.url for h in hits)