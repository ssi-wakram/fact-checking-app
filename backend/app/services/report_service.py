from typing import Optional

from app.agents.report import build_fact_check_report
from app.config import Settings, get_settings
from app.models.report import ReportRequest, ReportResponse
from app.tools.llm import LLMService, get_llm_service
from app.tools.llm_errors import LLMConfigurationError


class ReportService:
    def __init__(self, settings: Settings, llm: Optional[LLMService] = None) -> None:
        self._settings = settings
        self._llm = llm or get_llm_service()

    def _use_llm(self) -> bool:
        if self._settings.litellm_ready:
            return True
        if self._settings.demo_mode:
            return False
        raise LLMConfigurationError(
            "LiteLLM is not configured. Set LITELLM_* env vars or enable DEMO_MODE=true"
        )

    async def generate(self, request: ReportRequest) -> ReportResponse:
        report = await build_fact_check_report(
            request,
            llm=self._llm,
            use_llm=self._use_llm(),
        )
        return ReportResponse(report=report)


def get_report_service() -> ReportService:
    return ReportService(get_settings())