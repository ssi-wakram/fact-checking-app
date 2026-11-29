import pytest
from fastapi.testclient import TestClient
from uuid import uuid4

from app.config import get_settings
from app.main import app
from app.models.workflow import FactCheckRunRequest, FactCheckRunResponse
from app.services.workflow_service import WorkflowService
from app.tools.tavily import TavilySearchClient
from tests.test_workflow_integration import ARTICLE, _shared_source_search

client = TestClient(app)


async def _start_run_await_background(self, request: FactCheckRunRequest) -> FactCheckRunResponse:
    run_id = str(uuid4())
    await self._store.create(
        run_id,
        article_title=request.title,
        article_text=request.text,
    )
    await self._execute_run(run_id, request)
    record = await self._store.get(run_id)
    assert record is not None
    return FactCheckRunResponse(
        run_id=run_id,
        status=record.status,
        claim_count=record.claim_count,
        research_rounds=record.research_round,
        report=record.report,
        errors=list(record.errors),
    )


@pytest.fixture
def demo_settings(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("MAX_QUERIES_PER_RESEARCHER", "1")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_analyze_endpoints_full_path(demo_settings, monkeypatch):
    monkeypatch.setattr(TavilySearchClient, "search", _shared_source_search)
    monkeypatch.setattr(WorkflowService, "start_run", _start_run_await_background)

    start = client.post("/api/analyze", json={"title": "Test", "text": ARTICLE})
    assert start.status_code == 202
    body = start.json()
    execution_id = body["execution_id"]
    assert execution_id
    assert body["status"] in {"completed", "running"}

    state = client.get(f"/api/analysis/{execution_id}")
    assert state.status_code == 200
    payload = state.json()
    assert payload["status"] == "completed"
    assert payload["claim_count"] >= 1
    assert payload["events"]
    assert any(ev["phase"] == "verify" for ev in payload["events"])

    report = client.get(f"/api/analysis/{execution_id}/report")
    assert report.status_code == 200
    assert report.json()["report"]["report_id"]

    missing = client.get("/api/analysis/does-not-exist")
    assert missing.status_code == 404