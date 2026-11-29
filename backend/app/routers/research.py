from fastapi import APIRouter, Depends, HTTPException, status

from app.models.research import ResearchRequest, ResearchResponse
from app.services.research_service import ResearchService, get_research_service
from app.tools.llm_errors import LLMConfigurationError, LLMError, LLMResponseError
from app.tools.tavily_errors import TavilyConfigurationError, TavilyError

router = APIRouter(prefix="/api/v1", tags=["research"])


@router.post(
    "/research",
    response_model=ResearchResponse,
    summary="Run Researcher A and B over extracted claims",
)
async def research_claims(
    payload: ResearchRequest,
    service: ResearchService = Depends(get_research_service),
) -> ResearchResponse:
    try:
        return await service.research(payload)
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    except TavilyConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    except LLMResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    except (LLMError, TavilyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc