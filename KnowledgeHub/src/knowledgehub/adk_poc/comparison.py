from typing import Any


COMPARISON = [
    {
        "feature": "Workflow orchestration",
        "langgraph": "Explicit state graph with nodes and edges",
        "google_adk": "Agent-based orchestration",
    },
    {
        "feature": "State management",
        "langgraph": "Typed state shared across graph nodes",
        "google_adk": "Session state and agent context",
    },
    {
        "feature": "Tool calling",
        "langgraph": "Tools invoked through graph nodes",
        "google_adk": "Agent selects registered tools",
    },
    {
        "feature": "Checkpointing",
        "langgraph": "Graph checkpoint persistence",
        "google_adk": "Session persistence",
    },
    {
        "feature": "Human review",
        "langgraph": "Explicit human-in-the-loop workflow",
        "google_adk": "Requires application-specific review integration",
    },
    {
        "feature": "Streaming",
        "langgraph": "Graph state and node updates",
        "google_adk": "Agent execution events",
    },
    {
        "feature": "KnowledgeHub implementation",
        "langgraph": "Primary claim assessment workflow",
        "google_adk": "Small claim research proof of concept",
    },
]


def get_framework_comparison() -> list[dict[str, Any]]:

    return COMPARISON


def get_recommendation() -> dict:

    return {
        "recommended_framework": "LangGraph",
        "reason": (
            "KnowledgeHub already uses LangGraph for "
            "claim assessment, specialist coordination, "
            "checkpointing, and human review. "
            "Keeping LangGraph avoids unnecessary "
            "migration and preserves existing workflows."
        ),
        "google_adk_role": (
            "Proof of concept for comparing agent "
            "execution, tool calling, and session management."
        ),
        "migration_required": False,
    }


def generate_comparison_report() -> dict:

    return {
        "project": "KnowledgeHub",
        "comparison": get_framework_comparison(),
        "recommendation": get_recommendation(),
    }