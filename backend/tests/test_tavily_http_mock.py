import json

import httpx
import pytest

from app.config import get_settings
from app.tools.tavily import TavilySearchClient, get_tavily_client


@pytest.mark.asyncio
async def test_tavily_parses_http_response(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    get_settings.cache_clear()

    settings = get_settings()

    async def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://api.tavily.com/search"
        body = json.loads(request.content.decode())
        assert body["query"] == "renewables share 2024"
        return httpx.Response(
            200,
            json={
                "results": [
                    {
                        "title": "Official stats",
                        "url": "https://www.eia.gov/example",
                        "content": "Renewables supplied about 48% in Q3 2024.",
                        "score": 0.9,
                        "published_date": "2024-11-01",
                    }
                ]
            },
        )

    transport = httpx.MockTransport(handler)
    client = httpx.AsyncClient(transport=transport)
    tavily = TavilySearchClient(settings, client=client)
    tavily.reset_budget()
    hits = await tavily.search("renewables share 2024")
    assert len(hits) == 1
    assert hits[0].url == "https://www.eia.gov/example"
    assert hits[0].published_date == "2024-11-01"
    await client.aclose()
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    get_settings.cache_clear()
    get_tavily_client.cache_clear()