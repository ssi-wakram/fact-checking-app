from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from app.config import Settings
from app.models.workflow import WorkflowEvent
from app.tools.llm import LLMService
from app.tools.tavily import TavilySearchClient


@dataclass
class WorkflowGraphDeps:
    settings: Settings
    llm: LLMService
    tavily: TavilySearchClient
    event_sink: Optional[Callable[[WorkflowEvent], None]] = None


def get_deps(config: Dict[str, Any]) -> WorkflowGraphDeps:
    return config["configurable"]["deps"]