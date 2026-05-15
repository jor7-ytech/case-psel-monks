from langchain_core.messages import AIMessage, HumanMessage

from src.agent.graph import run_agent
from src.core.guardrails import validate_question_scope
from src.core.output_sanitizer import sanitize_output


def ask(question: str, callbacks: list | None = None, session_id: str | None = None) -> dict:
    validate_question_scope(question)
    return run_agent(question, callbacks=callbacks, thread_id=session_id)


def extract_answer(result: dict) -> tuple[str, list[str]]:
    messages = result.get("messages", [])
    last = messages[-1] if messages else None
    if not isinstance(last, AIMessage):
        return "", []

    content = last.content
    if isinstance(content, list):
        content = "".join(
            part["text"] for part in content if isinstance(part, dict) and "text" in part
        )
    content = sanitize_output(content)

    # Limita tool calls ao turno atual (apos o ultimo HumanMessage).
    last_human_idx = max(
        (i for i, m in enumerate(messages) if isinstance(m, HumanMessage)),
        default=-1,
    )
    # Sem HumanMessage no estado, retorna lista vazia para nao acumular tool calls do historico.
    current_turn = [] if last_human_idx == -1 else messages[last_human_idx + 1 :]
    tool_calls = [
        m.tool_calls[0]["name"] for m in current_turn if hasattr(m, "tool_calls") and m.tool_calls
    ]
    return content, tool_calls
