from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

SAMPLE_ARTICLE = (
    "The National Energy Council announced that renewable sources supplied 48% "
    "of grid electricity in Q3 2024, citing independent auditors."
)


def test_extract_demo_mode_returns_claims():
    response = client.post(
        "/api/v1/extract",
        json={"title": "Energy briefing", "text": SAMPLE_ARTICLE},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["claim_count"] >= 1
    assert len(data["claims"]) == data["claim_count"]
    first = data["claims"][0]
    assert first["claim_id"].startswith("C")
    assert "original_text" in first
    assert "normalized_claim" in first
    assert "verification_question" in first
    assert first["category"] in {
        "politics",
        "economics",
        "science",
        "health",
        "technology",
        "general_knowledge",
    }


def test_extract_rejects_empty_body():
    response = client.post("/api/v1/extract", json={"text": "  "})
    assert response.status_code == 422


def test_extract_requires_text_field():
    response = client.post("/api/v1/extract", json={})
    assert response.status_code == 422