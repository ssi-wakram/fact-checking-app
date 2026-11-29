from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers.extract import router as extract_router
from app.routers.research import router as research_router
from app.routers.skeptic import router as skeptic_router
from app.routers.verify import router as verify_router
from app.routers.report import router as report_router
from app.routers.runs import router as runs_router
from app.routers.analyze import router as analyze_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="Autonomous multi-agent AI fact-checking platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(extract_router)
app.include_router(research_router)
app.include_router(skeptic_router)
app.include_router(verify_router)
app.include_router(report_router)
app.include_router(runs_router)
app.include_router(analyze_router, prefix="/api")


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, object]:
    return {
        "status": "ok",
        "service": "fact-checking-app-api",
        "demo_mode": settings.demo_mode,
        "dependencies": {
            "litellm_configured": bool(
                settings.litellm_api_key
                and settings.litellm_base_url
                and settings.litellm_model
            ),
            "search_provider": "tavily" if settings.uses_tavily_api else "local",
        },
    }
