import threading
from functools import lru_cache
from typing import List, Optional

import httpx

from app.config import Settings, get_settings
from app.models.research import TavilySearchHit
from app.tools.tavily_errors import (
    TavilyBudgetExhaustedError,
    TavilyConfigurationError,
    TavilyError,
    TavilyRateLimitError,
)


class TavilySearchClient:
    SEARCH_URL = "https://api.tavily.com/search"

    def __init__(self, settings: Settings, client: Optional[httpx.AsyncClient] = None) -> None:
        self._settings = settings
        self._client = client
        self._budget_lock = threading.Lock()
        self._calls_made = 0

    def reset_budget(self) -> None:
        with self._budget_lock:
            self._calls_made = 0

    def _consume_budget(self) -> None:
        with self._budget_lock:
            if self._calls_made >= self._settings.max_tavily_calls_per_request:
                raise TavilyBudgetExhaustedError()
            self._calls_made += 1

    def _ensure_configured(self) -> None:
        if not self._settings.tavily_api_key and not self._settings.demo_mode:
            raise TavilyConfigurationError()

    async def search(
        self,
        query: str,
        *,
        max_results: Optional[int] = None,
    ) -> List[TavilySearchHit]:
        self._ensure_configured()
        self._consume_budget()

        if self._settings.demo_mode and not self._settings.tavily_api_key:
            return _demo_hits(query, max_results or self._settings.tavily_max_results)

        client = self._client or httpx.AsyncClient(timeout=self._settings.tavily_timeout_sec)
        owns_client = self._client is None
        try:
            payload = {
                "api_key": self._settings.tavily_api_key,
                "query": query,
                "search_depth": self._settings.tavily_search_depth,
                "max_results": max_results or self._settings.tavily_max_results,
                "include_raw_content": False,
            }
            response = await client.post(self.SEARCH_URL, json=payload)
            if response.status_code == 429:
                raise TavilyRateLimitError()
            if response.status_code >= 400:
                raise TavilyError(
                    f"Tavily search failed: HTTP {response.status_code}",
                    code="TAVILY_HTTP_ERROR",
                )
            data = response.json()
            results = data.get("results") or []
            hits: List[TavilySearchHit] = []
            for row in results:
                hits.append(
                    TavilySearchHit(
                        title=(row.get("title") or "Untitled").strip(),
                        url=(row.get("url") or "").strip(),
                        content=(row.get("content") or "").strip(),
                        score=float(row.get("score") or 0),
                        published_date=row.get("published_date"),
                        raw_content=row.get("raw_content"),
                    )
                )
            return [h for h in hits if h.url]
        finally:
            if owns_client:
                await client.aclose()

    @property
    def calls_made(self) -> int:
        return self._calls_made


def _demo_hits(query: str, max_results: int) -> List[TavilySearchHit]:
    q = query.lower()
    hits: List[TavilySearchHit] = []
    if "coal" in q or "electricity" in q:
        hits.append(
            TavilySearchHit(
                title="EIA - U.S. electricity generation by source",
                url="https://www.eia.gov/electricity/monthly/",
                content="In 2024, coal accounted for about 16% of U.S. utility-scale electricity generation.",
                score=0.92,
                published_date="2024-10-01",
            )
        )
    if "renewable" in q or "48" in q:
        hits.append(
            TavilySearchHit(
                title="EIA Electricity Monthly Update",
                url="https://www.eia.gov/electricity/monthly/update/",
                content="Renewables and nuclear together made up roughly 47–49% of generation in Q3 2024.",
                score=0.95,
                published_date="2024-11-15",
            )
        )
    if "contradict" in q or "alternative" in q or "investigative" in q:
        hits.append(
            TavilySearchHit(
                title="Independent grid analysis blog",
                url="https://example.org/grid-analysis-q3",
                content="Some analysts dispute the 48% renewable figure, citing different boundary definitions for 'grid' supply.",
                score=0.71,
            )
        )
    if not hits:
        hits.append(
            TavilySearchHit(
                title="No strong match (demo)",
                url="https://example.org/no-match",
                content="",
                score=0.1,
            )
        )
    return hits[:max_results]


@lru_cache
def get_tavily_client() -> TavilySearchClient:
    return TavilySearchClient(get_settings())