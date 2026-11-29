# Fact Checking App architecture

See the project README for repo layout. Planned modules:

- **agents** — LangGraph nodes (extractor, researchers, skeptic, verifier, report)
- **graph** — State, builder, conditional routing
- **tools** — LiteLLM client, Tavily search
- **models** — Pydantic schemas
- **services** — Orchestrator, run store, limits
