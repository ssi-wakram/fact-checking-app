import asyncio
from typing import List, Optional, Set

from app.agents.skeptic import run_skeptic_for_claim
from app.config import Settings, get_settings
from app.models.skeptic import ClaimSkepticResult, SkepticRequest, SkepticResponse
from app.tools.llm import LLMService, get_llm_service
from app.tools.llm_errors import LLMConfigurationError
from app.tools.tavily import TavilySearchClient, get_tavily_client
from app.tools.tavily_errors import TavilyConfigurationError


class SkepticService:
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

    def _validate_request(self, request: SkepticRequest) -> None:
        claim_ids: Set[str] = {c.claim_id for c in request.claims}
        research_ids: Set[str] = {r.claim_id for r in request.research}
        if not claim_ids.issubset(research_ids):
            missing = sorted(claim_ids - research_ids)
            raise ValueError(f"Missing researcher results for claims: {', '.join(missing)}")
        researchers_by_claim: dict[str, Set[str]] = {}
        for row in request.research:
            researchers_by_claim.setdefault(row.claim_id, set()).add(row.researcher)
        incomplete = [
            cid for cid in claim_ids if researchers_by_claim.get(cid, set()) != {"a", "b"}
        ]
        if incomplete:
            raise ValueError(
                "Skeptic requires Researcher A and B results for each claim; "
                f"incomplete: {', '.join(sorted(incomplete))}"
            )

    async def challenge(self, request: SkepticRequest) -> SkepticResponse:
        self._ensure_tavily()
        self._validate_request(request)
        use_llm = self._use_llm()
        self._tavily.reset_budget()

        semaphore = asyncio.Semaphore(self._settings.skeptic_concurrency)

        async def _one(claim_id: str):
            claim = next(c for c in request.claims if c.claim_id == claim_id)
            async with semaphore:
                return await run_skeptic_for_claim(
                    claim=claim,
                    research=request.research,
                    llm=self._llm,
                    tavily=self._tavily,
                    use_llm=use_llm,
                    max_queries=self._settings.max_skeptic_queries_per_claim,
                    max_results=self._settings.tavily_max_results,
                )

        tasks = [asyncio.create_task(_one(c.claim_id)) for c in request.claims]
        results: List[ClaimSkepticResult] = []
        for coro in asyncio.as_completed(tasks):
            results.append(await coro)
        results.sort(key=lambda r: r.claim_id)
        return SkepticResponse(result_count=len(results), results=results)


def get_skeptic_service() -> SkepticService:
    return SkepticService(get_settings())