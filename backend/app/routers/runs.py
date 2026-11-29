from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse

from app.models.workflow import FactCheckRunRequest, FactCheckRunResponse, RunStatusResponse
from app.services.workflow_service import WorkflowService, get_workflow_service

router = APIRouter(prefix="/api/v1", tags=["runs"])


@router.post(
    "/runs",
    response_model=FactCheckRunResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start a full Fact Checking App fact-check workflow",
)
async def start_fact_check_run(
    payload: FactCheckRunRequest,
    service: WorkflowService = Depends(get_workflow_service),
) -> FactCheckRunResponse:
    return await service.start_run(payload)


@router.get(
    "/runs/{run_id}",
    response_model=RunStatusResponse,
    summary="Get workflow run status",
)
async def get_run_status(
    run_id: str,
    service: WorkflowService = Depends(get_workflow_service),
) -> RunStatusResponse:
    record = await service.get_status(run_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")
    return record


@router.get(
    "/runs/{run_id}/events",
    summary="Stream workflow progress events (SSE)",
)
async def stream_run_events(
    run_id: str,
    service: WorkflowService = Depends(get_workflow_service),
) -> StreamingResponse:
    record = await service.get_status(run_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found")

    return StreamingResponse(
        service.stream_events(run_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )