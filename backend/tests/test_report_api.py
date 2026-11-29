from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_report_api_json_and_download():
    url = "https://www.eia.gov/monthly"
    payload = {
        "article_title": "Brief",
        "article_text": "Renewables supplied 48% in Q3 2024.",
        "claims": [
            {
                "claim_id": "C1",
                "original_text": "renewable sources supplied 48% of grid electricity in Q3 2024",
                "normalized_claim": "Renewable sources supplied 48% of grid electricity in Q3 2024.",
                "category": "science",
                "entities": [],
                "relevant_dates": [],
                "verification_question": "Did renewables supply 48%?",
                "importance": "high",
            }
        ],
        "verifications": [
            {
                "claim_id": "C1",
                "verdict": "SUPPORTED",
                "confidence_score": 80,
                "reasoning": "Aligned with EIA.",
                "supporting_evidence": [
                    {
                        "evidence_id": "E1",
                        "url": url,
                        "title": "EIA",
                        "excerpt": "Renewables near 48% in Q3 2024.",
                        "source": "researcher_a",
                    }
                ],
                "contradicting_evidence": [],
                "unresolved_questions": [],
                "research_iterations": [],
                "limitations": [],
                "research_rounds_executed": 0,
                "stop_reason": "ok",
            }
        ],
        "research": [
            {
                "claim_id": "C1",
                "researcher": "a",
                "queries_executed": ["q"],
                "evidence": [
                    {
                        "evidence_id": "E1",
                        "claim_id": "C1",
                        "researcher": "a",
                        "title": "EIA",
                        "url": url,
                        "retrieved_at": datetime.now(timezone.utc).isoformat(),
                        "excerpt": "Renewables near 48% in Q3 2024.",
                        "stance": "supports",
                        "relevance_explanation": "r",
                        "source_quality": "ok",
                        "query_used": "q",
                    }
                ],
                "warnings": [],
            },
            {
                "claim_id": "C1",
                "researcher": "b",
                "queries_executed": [],
                "evidence": [],
                "warnings": [],
            },
        ],
        "skeptic_results": [],
    }
    json_res = client.post("/api/v1/report", json=payload)
    assert json_res.status_code == 200
    body = json_res.json()["report"]
    assert body["markdown"]
    assert body["claims_analyzed"][0]["what_sources_say"]

    md_res = client.post("/api/v1/report/download", json=payload)
    assert md_res.status_code == 200
    assert url in md_res.text
    assert "attachment" in md_res.headers.get("content-disposition", "")