from typing import List, Optional

from app.agents.extractor import extract_claims_from_article
from app.config import Settings, get_settings
from app.models.extractor import ExtractArticleRequest, ExtractArticleResponse, ExtractedClaim
from app.tools.llm import LLMService, get_llm_service
from app.tools.llm_errors import LLMConfigurationError, LLMError


class ExtractorService:
    def __init__(self, settings: Settings, llm: Optional[LLMService] = None) -> None:
        self._settings = settings
        self._llm = llm or get_llm_service()

    def _should_use_llm(self) -> bool:
        if self._settings.litellm_ready:
            return True
        if self._settings.demo_mode:
            return False
        raise LLMConfigurationError(
            "LiteLLM is not configured. Set LITELLM_* env vars or enable DEMO_MODE=true"
        )

    async def extract(self, request: ExtractArticleRequest) -> ExtractArticleResponse:
        use_llm = self._should_use_llm()
        try:
            claims: List[ExtractedClaim] = await extract_claims_from_article(
                text=request.text,
                title=request.title,
                llm=self._llm,
                use_llm=use_llm,
                max_claims=self._settings.max_claims,
            )
        except LLMError:
            raise
        except Exception as exc:
            raise LLMError(
                f"Extractor failed unexpectedly: {exc}",
                code="EXTRACTOR_ERROR",
            ) from exc

        return ExtractArticleResponse(
            title=request.title,
            claim_count=len(claims),
            claims=claims,
        )


def get_extractor_service() -> ExtractorService:
    return ExtractorService(get_settings())