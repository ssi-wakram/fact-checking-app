from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import PlainTextResponse

from app.models.report import ReportRequest, ReportResponse
from app.services.report_service import ReportService, get_report_service
from app.tools.llm_errors import LLMConfigurationError, LLMError, LLMResponseError

router = APIRouter(prefix="/api/v1", tags=["report"])


@router.post(
    "/report",
    response_model=ReportResponse,
    summary="Generate structured fact-check report (JSON + markdown)",
)
async def generate_report(
    payload: ReportRequest,
    service: ReportService = Depends(get_report_service),
) -> ReportResponse:
    try:
        return await service.generate(payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_REPORT_REQUEST", "message": str(exc)},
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


@router.post(
    "/report/download",
    response_class=PlainTextResponse,
    summary="Generate report and return markdown for download",
)
async def download_report_markdown(
    payload: ReportRequest,
    service: ReportService = Depends(get_report_service),
) -> PlainTextResponse:
    try:
        result = await service.generate(payload)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "INVALID_REPORT_REQUEST", "message": str(exc)},
        ) from exc
    except LLMConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    except (LLMResponseError, LLMError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    return PlainTextResponse(
        content=result.report.markdown,
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{result.report.report_id}.md"'
        },
    )