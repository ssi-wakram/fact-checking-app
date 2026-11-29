from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

CLAIM = {
    "claim_id": "C1",
    "original_text": "renewable sources supplied 48% of grid electricity in Q3 2024",
    "normalized_claim": "Renewable sources supplied 48% of grid electricity in Q3 2024.",
    "category": "science",
    "entities": [],
    "relevant_dates": ["Q3 2024"],
    "verification_question": "Did renewables supply 48% in Q3 2024?",
    "importance": "high",
}

EVIDENCE = {
    "evidence_id": "E-a-1",
    "claim_id": "C1",
    "researcher": "a",
    "title": "EIA",
    "url": "https://www.eia.gov/monthly",
    "publisher": "eia.gov",
    "publication_date": "2024-11-01",
    "retrieved_at": datetime.now(timezone.utc).isoformat(),
    "excerpt": "Renewables and nuclear together made up roughly 47–49% of generation in Q3 2024.",
    "stance": "supports",
    "relevance_explanation": "Official stats",
    "source_quality": "ok",
    "query_used": "renewable q3",
}


def test_skeptic_endpoint_demo():
    research = [
        {
            "claim_id": "C1",
            "researcher": "a",
            "queries_executed": ["q1"],
            "evidence": [EVIDENCE],
            "warnings": [],
        },
        {
            "claim_id": "C1",
            "researcher": "b",
            "queries_executed": ["q2"],
            "evidence": [{**EVIDENCE, "evidence_id": "E-b-1", "researcher": "b"}],
            "warnings": [],
        },
    ]
    response = client.post(
        "/api/v1/skeptic",
        json={"claims": [CLAIM], "research": research},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["result_count"] == 1
    row = data["results"][0]
    assert row["claim_id"] == "C1"
    assert row["challenge_status"] in {"none", "low", "moderate", "high"}
    assert "objections" in row
    assert "counter_evidence" in row
    assert "source_quality_concerns" in row
    assert "missing_context" in row
    assert "suggested_follow_up_queries" in row


def test_skeptic_requires_both_researchers():
    response = client.post(
        "/api/v1/skeptic",
        json={
            "claims": [CLAIM],
            "research": [
                {
                    "claim_id": "C1",
                    "researcher": "a",
                    "queries_executed": [],
                    "evidence": [],
                    "warnings": [],
                }
            ],
        },
    )
    assert response.status_code == 422