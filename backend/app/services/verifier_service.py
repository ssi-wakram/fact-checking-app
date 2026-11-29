from typing import List, Optional

from app.config import Settings, get_settings
from app.graph.verifier_graph import VerifierGraphDeps, run_verifier_graph
from app.graph.state import VerifierGraphState
from app.models.verifier import VerifyClaimRequest, VerifyClaimResponse
from app.tools.llm import LLMService, get_llm_service
from app.tools.llm_errors import LLMConfigurationError
from app.tools.tavily import TavilySearchClient, get_tavily_client
from app.tools.tavily_errors import TavilyConfigurationError


class VerifierService:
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

    def _validate(self, request: VerifyClaimRequest) -> None:
        claim_id = request.claim.claim_id
        researchers = {r.researcher for r in request.research if r.claim_id == claim_id}
        if researchers != {"a", "b"}:
            raise ValueError("Verifier requires Researcher A and B evidence for the claim.")
        if request.skeptic.claim_id != claim_id:
            raise ValueError("Skeptic result claim_id must match the claim.")

    def _initial_queries(self, request: VerifyClaimRequest) -> List[str]:
        queries: List[str] = []
        for row in request.research:
            if row.claim_id == request.claim.claim_id:
                queries.extend(row.queries_executed)
        return queries

    async def verify(self, request: VerifyClaimRequest) -> VerifyClaimResponse:
        self._validate(request)
        if not self._settings.tavily_ready:
            raise TavilyConfigurationError()
        use_llm = self._use_llm()
        self._tavily.reset_budget()

        initial_state: VerifierGraphState = {
            "claim": request.claim,
            "skeptic": request.skeptic,
            "research": list(request.research),
            "research_round": 0,
            "max_research_rounds": self._settings.max_verifier_research_rounds,
            "executed_queries": self._initial_queries(request),
            "iteration_log": [],
            "final_result": None,
            "stop_reason": "",
            "use_llm": use_llm,
        }

        deps = VerifierGraphDeps(self._settings, self._llm, self._tavily)
        final = await run_verifier_graph(initial_state=initial_state, deps=deps)
        result = final.get("final_result")
        if not result:
            raise RuntimeError("Verifier graph finished without a result")
        return VerifyClaimResponse(result=result)


def get_verifier_service() -> VerifierService:
    return VerifierService(get_settings())