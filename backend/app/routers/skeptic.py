from fastapi import APIRouter, Depends, HTTPException, status

from app.models.skeptic import SkepticRequest, SkepticResponse
from app.services.skeptic_service import SkepticService, get_skeptic_service
from app.tools.llm_errors import LLMConfigurationError, LLMError, LLMResponseError
from app.tools.tavily_errors import TavilyConfigurationError, TavilyError

router = APIRouter(prefix="/api/v1", tags=["skeptic"])


@router.post(
    "/skeptic",
    response_model=SkepticResponse,
    summary="Challenge researcher evidence with the Skeptic Agent",
)
async def skeptic_challenge(
    payload: SkepticRequest,
    service: SkepticService = Depends(get_skeptic_service),
) -> SkepticResponse:
    try:
        return await service.challenge(payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_SKEPTIC_REQUEST", "message": str(exc)},
        ) from exc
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