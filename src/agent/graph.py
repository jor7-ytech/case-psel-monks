import logging
import time

from google.api_core.exceptions import GoogleAPICallError, NotFound, PermissionDenied
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import ToolNode

from src.agent.nodes import MODEL_NAME, TOOLS, agent_node, should_continue
from src.agent.state import AgentState
from src.core.exceptions import AgentError
from src.core.session_lock import session_lock
from src.observability import session_metrics
from src.observability.metrics import extract_metrics

logger = logging.getLogger(__name__)

RECURSION_LIMIT = 10

_builder = StateGraph(AgentState)
_builder.add_node("agent", agent_node)
_builder.add_node("tools", ToolNode(TOOLS, handle_tool_errors=True))
_builder.set_entry_point("agent")
_builder.add_conditional_edges("agent", should_continue, {"tools": "tools", "end": END})
_builder.add_edge("tools", "agent")

graph = _builder.compile(checkpointer=MemorySaver())


def run_agent(
    question: str,
    callbacks: list | None = None,
    thread_id: str | None = None,
) -> dict:
    logger.info("Agent invoked | question=%r thread_id=%s", question, thread_id)
    config: dict = {"recursion_limit": RECURSION_LIMIT}
    if callbacks:
        config["callbacks"] = callbacks
    tid = thread_id or "default"
    config.setdefault("configurable", {})["thread_id"] = tid
    started = time.perf_counter()
    try:
        with session_lock(tid):
            result = graph.invoke(
                {"messages": [HumanMessage(content=question)]},
                config=config,
            )
        elapsed = time.perf_counter() - started
        metrics = extract_metrics(result.get("messages", []), MODEL_NAME, elapsed)
        totals = session_metrics.record(tid, metrics)
        logger.info(
            "Agent finished | tempo=%.2fs llm_calls=%d tools=%s tokens=%d custo_usd=$%.6f "
            "| sessao: turnos=%d tokens=%d custo_brl=R$%.4f",
            metrics.elapsed_seconds,
            metrics.llm_calls,
            metrics.tools_used,
            metrics.total_tokens,
            metrics.cost_usd,
            totals.turns,
            totals.total_tokens,
            totals.cost_brl,
        )
        result["metrics"] = metrics
        result["session_totals"] = totals
        return result
    except GraphRecursionError as exc:
        logger.warning("Agent atingiu limite de recursao | question=%r", question)
        raise AgentError(
            "Agente excedeu o numero maximo de passos. Tente uma pergunta mais especifica."
        ) from exc
    except NotFound as exc:
        logger.error("Modelo Vertex AI nao encontrado: %s", exc)
        raise AgentError(
            "Modelo de IA indisponivel. Verifique se ele esta habilitado no projeto GCP."
        ) from exc
    except PermissionDenied as exc:
        logger.error("Vertex AI negou acesso: %s", exc)
        raise AgentError(
            "Acesso negado ao servico de IA. Verifique as permissoes do projeto GCP."
        ) from exc
    except GoogleAPICallError as exc:
        logger.error("Erro de API Vertex AI | %s: %s", type(exc).__name__, exc)
        raise AgentError(f"Erro no servico de IA: {type(exc).__name__}") from exc
    except ValueError as exc:
        # Validacao de argumentos de tool (days < 1, source invalido). Em condicoes normais
        # o ToolNode com handle_tool_errors=True intercepta antes; isso e defesa em profundidade.
        logger.warning("Erro de validacao de tool escapou: %s", exc)
        raise AgentError(str(exc)) from exc
