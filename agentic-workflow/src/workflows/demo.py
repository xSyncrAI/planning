"""A real, bounded LangGraph demo shared by the HTTP and CLI adapters."""

from collections.abc import Callable
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from src.contracts.demo import DemoRequest, DemoResult


class DemoState(TypedDict, total=False):
    request_id: str
    message: str
    normalized_message: str
    steps: list[str]
    result: dict


def normalize_message(state: DemoState) -> dict:
    return {
        "normalized_message": " ".join(state["message"].split()),
        "steps": [*state["steps"], "normalize_message"],
    }


def build_result(state: DemoState) -> dict:
    steps = [*state["steps"], "build_result"]
    return {
        "steps": steps,
        "result": {
            "schema_version": "1.0",
            "request_id": state["request_id"],
            "workflow_version": "demo-v1",
            "status": "completed",
            "demo": True,
            "normalized_message": state["normalized_message"],
            "steps": steps,
        },
    }


class DemoRunner:
    def __init__(self) -> None:
        graph = StateGraph(DemoState)
        graph.add_node("normalize_message", normalize_message)
        graph.add_node("build_result", build_result)
        graph.add_edge(START, "normalize_message")
        graph.add_edge("normalize_message", "build_result")
        graph.add_edge("build_result", END)
        self.graph = graph.compile()

    def __call__(self, request: DemoRequest) -> dict:
        state = self.graph.invoke(
            {
                "request_id": str(request.request_id),
                "message": request.message,
                "steps": [],
            }
        )
        return state["result"]


Runner = Callable[[DemoRequest], dict]


def execute_demo(request: DemoRequest, runner: Runner) -> DemoResult:
    result = DemoResult.model_validate(runner(request))
    if result.request_id != request.request_id:
        raise ValueError("Result correlation does not match the request")
    return result
