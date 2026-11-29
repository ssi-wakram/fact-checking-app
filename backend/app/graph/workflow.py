from typing import Any, Dict

from langgraph.graph import END, StateGraph

from app.graph.truthforge_state import TruthForgeState
from app.graph.workflow_nodes import (
    extract_node,
    report_node,
    research_node,
    route_after_extract,
    route_after_verify,
    skeptic_node,
    verify_node,
)


async def bump_research_round(state: TruthForgeState, config: Dict[str, Any]) -> Dict[str, Any]:
    return {"research_round": state.get("research_round", 0) + 1}


def build_truthforge_graph():
    graph = StateGraph(TruthForgeState)
    graph.add_node("extract", extract_node)
    graph.add_node("run_research", research_node)
    graph.add_node("skeptic", skeptic_node)
    graph.add_node("verify", verify_node)
    graph.add_node("bump_research_round", bump_research_round)
    graph.add_node("generate_report", report_node)

    graph.set_entry_point("extract")
    graph.add_conditional_edges(
        "extract",
        route_after_extract,
        {"run_research": "run_research", "end": END},
    )
    graph.add_edge("run_research", "skeptic")
    graph.add_edge("skeptic", "verify")
    graph.add_conditional_edges(
        "verify",
        route_after_verify,
        {
            "research_again": "bump_research_round",
            "report": "generate_report",
            "end": END,
        },
    )
    graph.add_edge("bump_research_round", "run_research")
    graph.add_edge("generate_report", END)
    return graph.compile()