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


def test_research_endpoint_demo_returns_two_researchers():
    response = client.post("/api/v1/research", json={"claims": [CLAIM]})
    assert response.status_code == 200
    data = response.json()
    assert data["result_count"] == 2
    researchers = {r["researcher"] for r in data["results"]}
    assert researchers == {"a", "b"}
    for row in data["results"]:
        assert row["claim_id"] == "C1"
        assert row["queries_executed"]
        for ev in row["evidence"]:
            assert ev["url"].startswith("http")
            assert ev["retrieved_at"]
            assert ev["stance"] in {"supports", "contradicts", "irrelevant"}


def test_research_requires_claims():
    response = client.post("/api/v1/research", json={"claims": []})
    assert response.status_code == 422


def test_research_concurrent_multiple_claims():
    claim2 = {**CLAIM, "claim_id": "C2", "normalized_claim": "Coal generates more than 60% of US power."}
    response = client.post("/api/v1/research", json={"claims": [CLAIM, claim2]})
    assert response.status_code == 200
    assert response.json()["result_count"] == 4