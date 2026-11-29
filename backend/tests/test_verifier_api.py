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

EV = {
    "evidence_id": "E-a-1",
    "claim_id": "C1",
    "researcher": "a",
    "title": "EIA",
    "url": "https://www.eia.gov/a",
    "retrieved_at": datetime.now(timezone.utc).isoformat(),
    "excerpt": "Renewables supplied 48% in Q3 2024.",
    "stance": "supports",
    "relevance_explanation": "Official",
    "source_quality": "ok",
    "query_used": "q",
}

SKEPTIC = {
    "claim_id": "C1",
    "challenge_status": "low",
    "objections": [],
    "counter_evidence": [],
    "source_quality_concerns": [],
    "missing_context": [],
    "suggested_follow_up_queries": [],
    "shared_source_warnings": [],
    "warnings": [],
}


def test_verify_endpoint_demo():
    payload = {
        "claim": CLAIM,
        "research": [
            {
                "claim_id": "C1",
                "researcher": "a",
                "queries_executed": ["qa"],
                "evidence": [EV],
                "warnings": [],
            },
            {
                "claim_id": "C1",
                "researcher": "b",
                "queries_executed": ["qb"],
                "evidence": [{**EV, "evidence_id": "E-b-1", "researcher": "b", "url": "https://eia.gov/b"}],
                "warnings": [],
            },
        ],
        "skeptic": SKEPTIC,
    }
    response = client.post("/api/v1/verify", json=payload)
    assert response.status_code == 200
    result = response.json()["result"]
    assert result["claim_id"] == "C1"
    assert result["verdict"] in {
        "SUPPORTED",
        "MOSTLY_SUPPORTED",
        "MISLEADING",
        "UNSUPPORTED",
        "CONTRADICTED",
        "INSUFFICIENT_EVIDENCE",
    }
    assert 0 <= result["confidence_score"] <= 100
    assert result["research_iterations"]
    assert result["stop_reason"]