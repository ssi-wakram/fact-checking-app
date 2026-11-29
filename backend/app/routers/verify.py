from fastapi import APIRouter, Depends, HTTPException, status

from app.models.verifier import VerifyClaimRequest, VerifyClaimResponse
from app.services.verifier_service import VerifierService, get_verifier_service
from app.tools.llm_errors import LLMConfigurationError, LLMError, LLMResponseError
from app.tools.tavily_errors import TavilyConfigurationError, TavilyError

router = APIRouter(prefix="/api/v1", tags=["verifier"])


@router.post(
    "/verify",
    response_model=VerifyClaimResponse,
    summary="Verify a claim using LangGraph conditional research loop",
)
async def verify_claim(
    payload: VerifyClaimRequest,
    service: VerifierService = Depends(get_verifier_service),
) -> VerifyClaimResponse:
    try:
        return await service.verify(payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_VERIFY_REQUEST", "message": str(exc)},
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