import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.models.report import FactCheckReport
from app.models.workflow import WorkflowEvent, utc_now


@dataclass
class RunRecord:
    run_id: str
    status: str
    started_at: datetime
    article_title: Optional[str] = None
    article_text: Optional[str] = None
    completed_at: Optional[datetime] = None
    events: List[WorkflowEvent] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    report: Optional[FactCheckReport] = None
    claim_count: int = 0
    research_round: int = 0
    claims: List[Dict[str, Any]] = field(default_factory=list)
    research: List[Dict[str, Any]] = field(default_factory=list)
    skeptic_results: List[Dict[str, Any]] = field(default_factory=list)
    verifications: List[Dict[str, Any]] = field(default_factory=list)
    queues: List[asyncio.Queue] = field(default_factory=list)

    def append_event(self, event: WorkflowEvent) -> None:
        self.events.append(event)
        self.apply_event_snapshot(event)
        for q in list(self.queues):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def apply_event_snapshot(self, event: WorkflowEvent) -> None:
        payload = event.payload or {}
        if payload.get("claims"):
            self.claims = list(payload["claims"])
            self.claim_count = len(self.claims)
        batch = payload.get("research_batch")
        if batch:
            self.research.extend(batch)
        if payload.get("skeptic_results"):
            self.skeptic_results = list(payload["skeptic_results"])
        if payload.get("verifications"):
            self.verifications = list(payload["verifications"])
        if "research_round" in payload and payload["research_round"] is not None:
            self.research_round = int(payload["research_round"])


class RunStore:
    def __init__(self) -> None:
        self._runs: Dict[str, RunRecord] = {}
        self._lock = asyncio.Lock()

    async def create(
        self,
        run_id: str,
        *,
        article_title: Optional[str] = None,
        article_text: Optional[str] = None,
    ) -> RunRecord:
        async with self._lock:
            record = RunRecord(
                run_id=run_id,
                status="queued",
                started_at=utc_now(),
                article_title=article_title,
                article_text=article_text,
            )
            self._runs[run_id] = record
            return record

    async def apply_final_snapshot(
        self,
        run_id: str,
        *,
        claims: Optional[List[Dict[str, Any]]] = None,
        research: Optional[List[Dict[str, Any]]] = None,
        skeptic_results: Optional[List[Dict[str, Any]]] = None,
        verifications: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        record = self._runs.get(run_id)
        if not record:
            return
        if claims is not None:
            record.claims = claims
            record.claim_count = len(claims)
        if research is not None:
            record.research = research
        if skeptic_results is not None:
            record.skeptic_results = skeptic_results
        if verifications is not None:
            record.verifications = verifications

    async def get(self, run_id: str) -> Optional[RunRecord]:
        return self._runs.get(run_id)

    def subscribe(self, run_id: str) -> asyncio.Queue:
        record = self._runs.get(run_id)
        if not record:
            raise KeyError(run_id)
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        record.queues.append(q)
        for ev in record.events:
            q.put_nowait(ev)
        return q

    async def update(
        self,
        run_id: str,
        *,
        status: Optional[str] = None,
        report: Optional[FactCheckReport] = None,
        claim_count: Optional[int] = None,
        research_round: Optional[int] = None,
        errors: Optional[List[str]] = None,
    ) -> None:
        record = self._runs.get(run_id)
        if not record:
            return
        if status:
            record.status = status
        if report is not None:
            record.report = report
        if claim_count is not None:
            record.claim_count = claim_count
        if research_round is not None:
            record.research_round = research_round
        if errors:
            record.errors.extend(errors)
        if status in {"completed", "failed", "no_claims"}:
            record.completed_at = utc_now()


_store = RunStore()


def get_run_store() -> RunStore:
    return _store