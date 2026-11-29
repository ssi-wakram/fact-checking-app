from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.models.analysis_api import (
    AnalysisReportResponse,
    AnalysisStateResponse,
    AnalyzeArticleRequest,
    AnalyzeStartResponse,
)
from app.models.workflow import FactCheckRunRequest
from app.services.workflow_service import WorkflowService, get_workflow_service

router = APIRouter(tags=["analysis"])


@router.post(
    "/analyze",
    response_model=AnalyzeStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Submit an article and start LangGraph fact-check execution",
)
async def start_analysis(
    payload: AnalyzeArticleRequest,
    service: WorkflowService = Depends(get_workflow_service),
) -> AnalyzeStartResponse:
    text = payload.resolved_text()
    run = await service.start_run(
        FactCheckRunRequest(title=payload.title, text=text),
    )
    return AnalyzeStartResponse(execution_id=run.run_id, status=run.status)


@router.get(
    "/analysis/{execution_id}",
    response_model=AnalysisStateResponse,
    summary="Current analysis state and accumulated results",
)
async def get_analysis_state(
    execution_id: str,
    service: WorkflowService = Depends(get_workflow_service),
) -> AnalysisStateResponse:
    state = await service.get_analysis(execution_id)
    if not state:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    return state


@router.get(
    "/analysis/{execution_id}/events",
    summary="Server-Sent Events stream of live workflow progress",
)
async def stream_analysis_events(
    execution_id: str,
    service: WorkflowService = Depends(get_workflow_service),
) -> StreamingResponse:
    if not await service.get_status(execution_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
    return StreamingResponse(
        service.stream_events(execution_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/analysis/{execution_id}/report",
    response_model=AnalysisReportResponse,
    summary="Final structured fact-check report",
)
async def get_analysis_report(
    execution_id: str,
    service: WorkflowService = Depends(get_workflow_service),
) -> AnalysisReportResponse:
    report = await service.get_report(execution_id)
    if not report:
        record = await service.get_analysis(execution_id)
        if not record:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis not found")
        if record.status in {"running", "queued"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Report not ready; analysis still in progress",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Report unavailable for this analysis",
        )
    return report