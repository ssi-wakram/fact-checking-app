from typing import List

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app
from app.models.research import TavilySearchHit
from app.models.workflow import FactCheckRunRequest, WorkflowPhase
from app.services.workflow_service import WorkflowService
from app.tools.llm import LLMService
from app.tools.tavily import TavilySearchClient


SHARED_URL = "https://www.eia.gov/shared-demo-source"
SHARED_CONTENT = (
    "Renewables supplied about 48% of U.S. utility-scale electricity generation in Q3 2024."
)

ARTICLE = (
    "According to industry trackers, renewables supplied about 48% of U.S. "
    "utility-scale electricity generation in Q3 2024."
)


async def _shared_source_search(
    self,
    query: str,
    *,
    max_results=None,
) -> List[TavilySearchHit]:
    return [
        TavilySearchHit(
            title="EIA electricity overview (demo)",
            url=SHARED_URL,
            content=SHARED_CONTENT,
            score=0.95,
            published_date="2024-11-01",
        )
    ]


@pytest.fixture
def workflow_settings(monkeypatch) -> Settings:
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("MAX_VERIFIER_RESEARCH_ROUNDS", "2")
    monkeypatch.setenv("MAX_QUERIES_PER_RESEARCHER", "1")
    get_settings.cache_clear()
    return get_settings()


@pytest.mark.asyncio
async def test_full_workflow_triggers_verifier_reresearch(monkeypatch, workflow_settings):
    monkeypatch.setattr(TavilySearchClient, "search", _shared_source_search)

    tavily = TavilySearchClient(workflow_settings)
    tavily.reset_budget()
    llm = LLMService(workflow_settings)
    service = WorkflowService(workflow_settings, llm=llm, tavily=tavily)

    request = FactCheckRunRequest(
        title="Grid mix Q3 2024",
        text=ARTICLE,
    )
    result = await service.run_sync(request)

    assert result.status == "completed"
    assert result.claim_count >= 1
    assert result.research_rounds >= 1
    assert result.report is not None
    assert result.report.report_id


@pytest.mark.asyncio
async def test_workflow_emits_real_node_progress(monkeypatch, workflow_settings):
    events = []

    async def _search(self, query: str, *, max_results=None):
        return await _shared_source_search(self, query, max_results=max_results)

    monkeypatch.setattr(TavilySearchClient, "search", _search)

    from app.graph.truthforge_state import TruthForgeState
    from app.graph.workflow import build_truthforge_graph
    from app.graph.workflow_deps import WorkflowGraphDeps
    from app.models.workflow import utc_now

    tavily = TavilySearchClient(workflow_settings)
    tavily.reset_budget()
    llm = LLMService(workflow_settings)

    def sink(event):
        events.append(event)

    deps = WorkflowGraphDeps(
        settings=workflow_settings,
        llm=llm,
        tavily=tavily,
        event_sink=sink,
    )

    initial: TruthForgeState = {
        "run_id": "test-run-1",
        "started_at": utc_now().isoformat(),
        "article_title": "Demo",
        "article_text": ARTICLE,
        "claims": [],
        "research": [],
        "skeptic_results": [],
        "verifications": [],
        "research_round": 0,
        "max_research_rounds": workflow_settings.max_verifier_research_rounds,
        "executed_queries": [],
        "pending_research": [],
        "events": [],
        "errors": [],
        "status": "running",
        "use_llm": False,
        "event_seq": 0,
    }

    graph = build_truthforge_graph()
    final = await graph.ainvoke(initial, config={"configurable": {"deps": deps}})

    assert final.get("status") == "completed"
    phases = {e.phase for e in events}
    assert WorkflowPhase.EXTRACT in phases
    assert WorkflowPhase.RESEARCH in phases
    assert WorkflowPhase.SKEPTIC in phases
    assert WorkflowPhase.VERIFY in phases
    assert WorkflowPhase.REPORT in phases
    verify_continue = [
        e for e in events if e.phase == WorkflowPhase.VERIFY and e.payload.get("decision") == "continue_research"
    ]
    assert verify_continue, "Expected verifier to request additional research"
    assert final.get("research_round", 0) >= 1


def test_runs_api_accepts_article_and_returns_run_id(workflow_settings):
    # TestClient uses same demo settings from conftest autouse
    client = TestClient(app)
    response = client.post(
        "/api/v1/runs",
        json={"title": "API test", "text": ARTICLE},
    )
    assert response.status_code == 202
    body = response.json()
    assert body["run_id"]
    assert body["status"] in {"running", "completed", "failed", "no_claims"}