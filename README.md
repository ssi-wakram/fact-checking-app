# TRUTHFORGE

Autonomous multi-agent AI fact-checking platform (hackathon project).

## Repository layout

```
fact-checking-app/
├── frontend/          # Next.js (TypeScript, Tailwind)
├── backend/           # FastAPI + LangGraph (Python)
├── docs/
├── .env.example
├── .gitignore
└── README.md
```

Frontend and backend run **independently**; configure the API URL in `frontend/.env.local`.

## Prerequisites

- Node.js 20+
- Python 3.11+ (3.9+ may work for the scaffold)
- npm (or pnpm)

## Backend setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # add keys when ready; not required for /health
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Verify: [http://localhost:8000/health](http://localhost:8000/health)

**Extractor (MVP):** `POST /api/v1/extract` with JSON `{"title": "...", "text": "..."}`.  
With `DEMO_MODE=true` and no LiteLLM keys, a deterministic heuristic extractor runs for local dev.  
For production extraction, set `LITELLM_API_KEY`, `LITELLM_BASE_URL`, and `LITELLM_MODEL`.

**Researchers:** `POST /api/v1/research` with JSON `{"claims": [<ExtractedClaim>, ...]}`.  
Runs **Researcher A** and **Researcher B** per claim (concurrent, bounded by `RESEARCH_CONCURRENCY`).  
Requires `TAVILY_API_KEY` or `DEMO_MODE=true` for mock Tavily hits.

**Skeptic:** `POST /api/v1/skeptic` with `{"claims": [...], "research": [<ClaimResearchResult>, ...]}`.  
Requires Researcher A **and** B results per claim. Returns objections, counter-evidence, quality concerns, and `challenge_status`.

**Verifier (LangGraph):** `POST /api/v1/verify` with claim + research + skeptic.  
Uses **LiteLLM** (not a direct Gemini SDK) with a conditional research loop (`MAX_VERIFIER_RESEARCH_ROUNDS`, default 2).

**Report:** `POST /api/v1/report` (JSON + embedded markdown) or `POST /api/v1/report/download` (Markdown file).  
Requires claims, verifications, and researcher evidence — citations must trace to researcher/skeptic URLs only.

**Full pipeline (LangGraph):**  
- Frontend: `POST /api/analyze` → `GET /api/analysis/{id}` → SSE `GET /api/analysis/{id}/events` → `GET /api/analysis/{id}/report`  
- Legacy: `POST /api/v1/runs` … same workflow  
Runs Extractor → parallel Researchers A/B → Skeptic → Verifier (optional re-research loop) → Report.  
Bounded by `MAX_VERIFIER_RESEARCH_ROUNDS` and `RUN_TIMEOUT_SEC`.

Run tests:

```bash
cd backend && source .venv/bin/activate && pytest
```

## Frontend setup

```bash
cd frontend
npm install
cp .env.example .env.local      # optional; set NEXT_PUBLIC_API_URL
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) — submit an article to hit `POST /api/analyze` on the backend (`NEXT_PUBLIC_API_URL` in `frontend/.env.local`).

## Environment variables

All API keys live in **backend/.env** only. Do not put `LITELLM_*` or `TAVILY_*` in the frontend.

| Variable | Where | Purpose |
|----------|--------|---------|
| `LITELLM_API_KEY` | backend | SSI LiteLLM gateway |
| `LITELLM_BASE_URL` | backend | OpenAI-compatible base URL |
| `LITELLM_MODEL` | backend | Claude model route |
| `TAVILY_API_KEY` | backend | Web search |
| `NEXT_PUBLIC_API_URL` | frontend | Backend base URL (default `http://localhost:8000`) |

## License

Hackathon / MIT — TBD
