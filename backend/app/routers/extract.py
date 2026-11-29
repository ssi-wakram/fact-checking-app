from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError

from app.models.extractor import ExtractArticleRequest, ExtractArticleResponse
from app.services.extractor_service import ExtractorService, get_extractor_service
from app.tools.llm_errors import LLMConfigurationError, LLMError, LLMResponseError

router = APIRouter(prefix="/api/v1", tags=["extractor"])


@router.post(
    "/extract",
    response_model=ExtractArticleResponse,
    summary="Extract verifiable factual claims from an article",
)
async def extract_article(
    payload: ExtractArticleRequest,
    service: ExtractorService = Depends(get_extractor_service),
) -> ExtractArticleResponse:
    try:
        return await service.extract(payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    except LLMResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    except LLMError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc