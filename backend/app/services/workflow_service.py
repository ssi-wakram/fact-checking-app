import asyncio
import json
from typing import AsyncIterator, List, Optional
from uuid import uuid4

from app.config import Settings, get_settings
from app.graph.truthforge_state import TruthForgeState
from app.graph.workflow import build_truthforge_graph
from app.graph.workflow_deps import WorkflowGraphDeps
from app.models.analysis_api import AnalysisReportResponse, AnalysisStateResponse
from app.models.workflow import (
    FactCheckRunRequest,
    FactCheckRunResponse,
    RunStatusResponse,
    WorkflowEvent,
    utc_now,
)
from app.services.run_store import RunStore, get_run_store
from app.tools.llm import LLMService, get_llm_service
from app.tools.llm_errors import LLMConfigurationError
from app.tools.tavily import TavilySearchClient, get_tavily_client
from app.tools.tavily_errors import TavilyConfigurationError


class WorkflowService:
    def __init__(
        self,
        settings: Settings,
        llm: Optional[LLMService] = None,
        tavily: Optional[TavilySearchClient] = None,
        store: Optional[RunStore] = None,
    ) -> None:
        self._settings = settings
        self._llm = llm or get_llm_service()
        self._tavily = tavily or get_tavily_client()
        self._store = store or get_run_store()

    def _use_llm(self) -> bool:
        if self._settings.litellm_ready:
            return True
        if self._settings.demo_mode:
            return False
        raise LLMConfigurationError()

    def _ensure_tavily(self) -> None:
        if not self._settings.tavily_ready:
            raise TavilyConfigurationError()

    async def start_run(self, request: FactCheckRunRequest) -> FactCheckRunResponse:
        run_id = str(uuid4())
        await self._store.create(
            run_id,
            article_title=request.title,
            article_text=request.text,
        )
        asyncio.create_task(self._execute_run(run_id, request))
        return FactCheckRunResponse(
            run_id=run_id,
            status="running",
            claim_count=0,
            research_rounds=0,
        )

    async def get_analysis(self, execution_id: str) -> Optional[AnalysisStateResponse]:
        record = await self._store.get(execution_id)
        if not record:
            return None
        return AnalysisStateResponse(
            execution_id=execution_id,
            status=record.status,
            started_at=record.started_at,
            completed_at=record.completed_at,
            article_title=record.article_title,
            article_text=record.article_text,
            research_round=record.research_round,
            claim_count=record.claim_count,
            errors=list(record.errors),
            has_report=record.report is not None,
            claims=list(record.claims),
            research=list(record.research),
            skeptic_results=list(record.skeptic_results),
            verifications=list(record.verifications),
            events=[e.model_dump(mode="json") for e in record.events],
        )

    async def get_report(self, execution_id: str) -> Optional[AnalysisReportResponse]:
        record = await self._store.get(execution_id)
        if not record or not record.report:
            return None
        return AnalysisReportResponse(
            execution_id=execution_id,
            status=record.status,
            report=record.report,
        )

    async def get_status(self, run_id: str) -> Optional[RunStatusResponse]:
        record = await self._store.get(run_id)
        if not record:
            return None
        return RunStatusResponse(
            run_id=run_id,
            status=record.status,
            started_at=record.started_at,
            completed_at=record.completed_at,
            claim_count=record.claim_count,
            research_round=record.research_round,
            errors=record.errors,
            has_report=record.report is not None,
        )

    async def stream_events(self, run_id: str) -> AsyncIterator[str]:
        record = await self._store.get(run_id)
        if not record:
            yield f"event: error\ndata: {json.dumps({'message': 'Run not found'})}\n\n"
            return
        queue = self._store.subscribe(run_id)
        while True:
            if record.status in {"completed", "failed", "no_claims"} and queue.empty():
                yield f"event: run.completed\ndata: {json.dumps({'run_id': run_id, 'status': record.status})}\n\n"
                break
            try:
                event: WorkflowEvent = await asyncio.wait_for(queue.get(), timeout=15.0)
                payload = event.model_dump(mode="json")
                yield f"id: {event.seq}\nevent: agent.progress\ndata: {json.dumps(payload)}\n\n"
            except asyncio.TimeoutError:
                yield f"event: heartbeat\ndata: {json.dumps({'run_id': run_id})}\n\n"
                if record.status in {"completed", "failed", "no_claims"}:
                    yield f"event: run.completed\ndata: {json.dumps({'run_id': run_id, 'status': record.status})}\n\n"
                    break

    async def _execute_run(self, run_id: str, request: FactCheckRunRequest) -> None:
        record = await self._store.get(run_id)
        if not record:
            return
        await self._store.update(run_id, status="running")

        def sink(event: WorkflowEvent) -> None:
            record.append_event(event)

        deps = WorkflowGraphDeps(
            settings=self._settings,
            llm=self._llm,
            tavily=self._tavily,
            event_sink=sink,
        )

        initial: TruthForgeState = {
            "run_id": run_id,
            "started_at": utc_now().isoformat(),
            "article_title": request.title,
            "article_text": request.text,
            "claims": [],
            "research": [],
            "skeptic_results": [],
            "verifications": [],
            "research_round": 0,
            "max_research_rounds": self._settings.max_verifier_research_rounds,
            "executed_queries": [],
            "pending_research": [],
            "final_report": None,
            "events": [],
            "errors": [],
            "status": "running",
            "use_llm": False,
            "event_seq": 0,
        }

        try:
            self._ensure_tavily()
            initial["use_llm"] = self._use_llm()
        except (LLMConfigurationError, TavilyConfigurationError) as exc:
            if not self._settings.demo_mode:
                await self._store.update(run_id, status="failed", errors=[str(exc)])
                return

        graph = build_truthforge_graph()
        config = {"configurable": {"deps": deps}}

        try:
            final = await asyncio.wait_for(
                graph.ainvoke(initial, config=config),
                timeout=self._settings.run_timeout_sec,
            )
        except asyncio.TimeoutError:
            await self._store.update(
                run_id,
                status="failed",
                errors=[f"Run exceeded timeout {self._settings.run_timeout_sec}s"],
            )
            return
        except Exception as exc:
            await self._store.update(run_id, status="failed", errors=[str(exc)])
            return

        for err in final.get("errors", []):
            record.errors.append(err)

        status = final.get("status", "failed")
        report = final.get("final_report")
        claims = final.get("claims", [])
        await self._store.apply_final_snapshot(
            run_id,
            claims=[c.model_dump(mode="json") for c in claims],
            research=[r.model_dump(mode="json") for r in final.get("research", [])],
            skeptic_results=[
                s.model_dump(mode="json") for s in final.get("skeptic_results", [])
            ],
            verifications=[
                v.model_dump(mode="json") for v in final.get("verifications", [])
            ],
        )
        await self._store.update(
            run_id,
            status=status,
            report=report,
            claim_count=len(claims),
            research_round=final.get("research_round", 0),
            errors=list(final.get("errors", [])),
        )

    async def run_sync(self, request: FactCheckRunRequest) -> FactCheckRunResponse:
        """Blocking run for tests without background task timing issues."""

        self._ensure_tavily()
        use_llm = self._use_llm() if self._settings.litellm_ready or not self._settings.demo_mode else False
        if not self._settings.litellm_ready and self._settings.demo_mode:
            use_llm = False
        elif not self._settings.litellm_ready:
            raise LLMConfigurationError()

        run_id = str(uuid4())
        events: List[WorkflowEvent] = []

        def sink(event: WorkflowEvent) -> None:
            events.append(event)

        deps = WorkflowGraphDeps(
            settings=self._settings,
            llm=self._llm,
            tavily=self._tavily,
            event_sink=sink,
        )
        self._tavily.reset_budget()

        initial: TruthForgeState = {
            "run_id": run_id,
            "started_at": utc_now().isoformat(),
            "article_title": request.title,
            "article_text": request.text,
            "claims": [],
            "research": [],
            "skeptic_results": [],
            "verifications": [],
            "research_round": 0,
            "max_research_rounds": self._settings.max_verifier_research_rounds,
            "executed_queries": [],
            "pending_research": [],
            "events": [],
            "errors": [],
            "status": "running",
            "use_llm": use_llm,
            "event_seq": 0,
        }

        graph = build_truthforge_graph()
        final = await graph.ainvoke(initial, config={"configurable": {"deps": deps}})
        return FactCheckRunResponse(
            run_id=run_id,
            status=final.get("status", "failed"),
            claim_count=len(final.get("claims", [])),
            research_rounds=final.get("research_round", 0),
            report=final.get("final_report"),
            errors=list(final.get("errors", [])),
        )


def get_workflow_service() -> WorkflowService:
    return WorkflowService(get_settings())