from __future__ import annotations

from datetime import datetime
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from .agent import ask_analysis_agent
from .analytics import should_execute_analysis
from .mcp_client import call_mcp_tool
from .models import ChatMessage, DataSourceProfile


# ---------------------------------------------------------------------------
# Estado compartilhado entre todos os nós do grafo
# ---------------------------------------------------------------------------

class AgentState(TypedDict):
    user_request: str
    profile_dict: dict[str, Any]       # DataSourceProfile.model_dump()
    file_path: str
    entity_name: str | None
    chat_history: list[dict[str, str]] # ChatMessage serializado
    execution_result: dict[str, Any] | None
    mcp_calls: list[dict[str, Any]]    # calls registradas para o histórico do Streamlit
    response: str


# ---------------------------------------------------------------------------
# Nós do grafo
# ---------------------------------------------------------------------------

def router_node(state: AgentState) -> AgentState:
    """Nó de entrada — não executa nada, apenas deixa o conditional_edge decidir."""
    return state


def analysis_node(state: AgentState) -> AgentState:
    """Chama a tool MCP de agrupamento e salva o resultado no estado."""
    arguments = {
        "file_path": state["file_path"],
        "user_request": state["user_request"],
        "entity_name": state["entity_name"],
    }

    result = call_mcp_tool("run_grouped_analysis_tool", arguments)

    mcp_call = {
        "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "tool_name": "run_grouped_analysis_tool",
        "arguments": arguments,
        "result": result,
    }

    return {
        **state,
        "execution_result": result,
        "mcp_calls": list(state.get("mcp_calls") or []) + [mcp_call],
    }


def response_node(state: AgentState) -> AgentState:
    """Chama o agente Groq com o contexto completo e salva a resposta."""
    profile = DataSourceProfile.model_validate(state["profile_dict"])
    history = [ChatMessage(**msg) for msg in (state.get("chat_history") or [])]

    answer = ask_analysis_agent(
        user_question=state["user_request"],
        profile=profile,
        history=history,
        execution_result=state.get("execution_result"),
    )

    return {**state, "response": answer}


# ---------------------------------------------------------------------------
# Roteador condicional
# ---------------------------------------------------------------------------

def _should_analyze(state: AgentState) -> str:
    """Decide se o pedido precisa de execução analítica antes de ir ao LLM."""
    if should_execute_analysis(state["user_request"]):
        return "analysis_node"
    return "response_node"


# ---------------------------------------------------------------------------
# Construção do grafo (compilado uma vez no módulo)
# ---------------------------------------------------------------------------

def _build_graph() -> Any:
    graph = StateGraph(AgentState)

    graph.add_node("router_node", router_node)
    graph.add_node("analysis_node", analysis_node)
    graph.add_node("response_node", response_node)

    graph.add_edge(START, "router_node")
    graph.add_conditional_edges(
        "router_node",
        _should_analyze,
        {
            "analysis_node": "analysis_node",
            "response_node": "response_node",
        },
    )
    graph.add_edge("analysis_node", "response_node")
    graph.add_edge("response_node", END)

    return graph.compile()


agent_graph = _build_graph()
