"""Coleta de metricas de execucao do agente para observabilidade e auditoria.

Extrai tempo, chamadas ao LLM, tools usadas, tokens e custo estimado a partir
das mensagens do turno atual (apos o ultimo HumanMessage) do estado do grafo.
"""

from dataclasses import asdict, dataclass
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from src.observability.pricing import cost_brl, cost_usd


@dataclass
class RunMetrics:
    model: str
    elapsed_seconds: float
    llm_calls: int
    tool_calls: int
    tools_used: list[str]
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost_usd: float
    cost_brl: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _current_turn(messages: list) -> list:
    # O turno atual comeca apos o ultimo HumanMessage. Sem o slice, o MemorySaver
    # faria os contadores acumularem mensagens dos turnos anteriores.
    for i in range(len(messages) - 1, -1, -1):
        if isinstance(messages[i], HumanMessage):
            return messages[i + 1 :]
    return messages


def extract_metrics(messages: list, model: str, elapsed_seconds: float) -> RunMetrics:
    llm_calls = 0
    tool_calls = 0
    tools_used: list[str] = []
    input_tokens = 0
    output_tokens = 0

    for msg in _current_turn(messages):
        if not isinstance(msg, AIMessage):
            continue
        llm_calls += 1
        usage = getattr(msg, "usage_metadata", None) or {}
        input_tokens += usage.get("input_tokens", 0)
        output_tokens += usage.get("output_tokens", 0)
        if msg.tool_calls:
            for tc in msg.tool_calls:
                tool_calls += 1
                tools_used.append(tc["name"])

    total_tokens = input_tokens + output_tokens
    return RunMetrics(
        model=model,
        elapsed_seconds=round(elapsed_seconds, 2),
        llm_calls=llm_calls,
        tool_calls=tool_calls,
        tools_used=tools_used,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        total_tokens=total_tokens,
        cost_usd=round(cost_usd(model, input_tokens, output_tokens), 6),
        cost_brl=round(cost_brl(model, input_tokens, output_tokens), 4),
    )
