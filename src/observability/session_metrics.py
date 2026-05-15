"""Acumulador de metricas por sessao para auditoria de custos.

Soma os valores precisos retornados pela API do Vertex AI a cada turno,
mantendo o total acumulado por session_id em memoria. Thread-safe.
"""

import threading
from dataclasses import asdict, dataclass
from typing import Any

from src.observability.metrics import RunMetrics


@dataclass
class SessionTotals:
    session_id: str
    turns: int
    llm_calls: int
    tool_calls: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    elapsed_seconds: float
    cost_usd: float
    cost_brl: float

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


_sessions: dict[str, SessionTotals] = {}
_lock = threading.Lock()


def record(session_id: str, metrics: RunMetrics) -> SessionTotals:
    with _lock:
        totals = _sessions.get(session_id)
        if totals is None:
            totals = SessionTotals(
                session_id=session_id,
                turns=0,
                llm_calls=0,
                tool_calls=0,
                input_tokens=0,
                output_tokens=0,
                total_tokens=0,
                elapsed_seconds=0.0,
                cost_usd=0.0,
                cost_brl=0.0,
            )
            _sessions[session_id] = totals
        totals.turns += 1
        totals.llm_calls += metrics.llm_calls
        totals.tool_calls += metrics.tool_calls
        totals.input_tokens += metrics.input_tokens
        totals.output_tokens += metrics.output_tokens
        totals.total_tokens += metrics.total_tokens
        totals.elapsed_seconds = round(totals.elapsed_seconds + metrics.elapsed_seconds, 2)
        totals.cost_usd = round(totals.cost_usd + metrics.cost_usd, 6)
        totals.cost_brl = round(totals.cost_brl + metrics.cost_brl, 4)
        return totals


def get(session_id: str) -> SessionTotals | None:
    with _lock:
        return _sessions.get(session_id)


def reset(session_id: str) -> None:
    with _lock:
        _sessions.pop(session_id, None)
