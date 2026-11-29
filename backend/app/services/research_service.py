import asyncio
from typing import List, Optional

from app.agents.researcher import run_researcher_for_claim
from app.config import Settings, get_settings
from app.models.extractor import ExtractedClaim
from app.models.research import (
    ClaimResearchResult,
    ResearchRequest,
    ResearchResponse,
    ResearcherId,
)
from app.tools.llm import LLMService, get_llm_service
from app.tools.llm_errors import LLMConfigurationError
from app.tools.tavily import TavilySearchClient, get_tavily_client
from app.tools.tavily_errors import TavilyConfigurationError


class ResearchService:
    def __init__(
        self,
        settings: Settings,
        llm: Optional[LLMService] = None,
        tavily: Optional[TavilySearchClient] = None,
    ) -> None:
        self._settings = settings
        self._llm = llm or get_llm_service()
        self._tavily = tavily or get_tavily_client()

    def _use_llm(self) -> bool:
        if self._settings.litellm_ready:
            return True
        if self._settings.demo_mode:
            return False
        raise LLMConfigurationError(
            "LiteLLM is not configured. Set LITELLM_* env vars or enable DEMO_MODE=true"
        )

    def _ensure_tavily(self) -> None:
        if not self._settings.tavily_ready:
            raise TavilyConfigurationError()

    async def research(self, request: ResearchRequest) -> ResearchResponse:
        self._ensure_tavily()
        use_llm = self._use_llm()
        self._tavily.reset_budget()

        semaphore = asyncio.Semaphore(self._settings.research_concurrency)

        async def _one(claim: ExtractedClaim, researcher: ResearcherId):
            async with semaphore:
                evidence, queries, warnings = await run_researcher_for_claim(
                    claim=claim,
                    researcher=researcher,
                    llm=self._llm,
                    tavily=self._tavily,
                    use_llm=use_llm,
                    max_queries=self._settings.max_queries_per_researcher,
                    max_results=self._settings.tavily_max_results,
                )
            return ClaimResearchResult(
                claim_id=claim.claim_id,
                researcher=researcher,
                queries_executed=queries,
                evidence=evidence,
                warnings=warnings,
            )

        tasks: List[asyncio.Task] = []
        for claim in request.claims:
            tasks.append(asyncio.create_task(_one(claim, "a")))
            tasks.append(asyncio.create_task(_one(claim, "b")))

        results: List[ClaimResearchResult] = []
        for coro in asyncio.as_completed(tasks):
            result = await coro
            results.append(result)

        results.sort(key=lambda r: (r.claim_id, r.researcher))
        return ResearchResponse(result_count=len(results), results=results)


def get_research_service() -> ResearchService:
    return ResearchService(get_settings())