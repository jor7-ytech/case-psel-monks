import logging
import warnings

from google.api_core.exceptions import GoogleAPICallError
from langchain_core.messages import SystemMessage, trim_messages
from langchain_google_vertexai import ChatVertexAI  # noqa: PGH003
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from src.agent.state import AgentState
from src.core.config import settings
from src.prompts.system import SYSTEM_PROMPT
from src.tools.breakdown_by_category import get_channel_breakdown_by_category
from src.tools.demographics import get_channel_demographics
from src.tools.performance import get_channel_performance_ranking
from src.tools.period_comparison import get_period_comparison
from src.tools.traffic import get_traffic_volume
from src.tools.trend import get_weekly_trend

# Modelo Vertex AI usado pelo agente. Centralizado aqui para que o modulo
# de observabilidade calcule o custo com o pricing correto.
MODEL_NAME = "gemini-3.1-flash-lite"

# Janela maxima de tokens de historico enviada ao LLM por turno.
# Mantem as mensagens mais recentes; descarta as mais antigas quando excede o limite.
# O SystemMessage e a pergunta atual NAO contam neste limite (sao adicionados depois).
_MAX_HISTORY_TOKENS = 6000

logger = logging.getLogger(__name__)


def _approx_tokens(messages) -> int:
    """Estimativa de tokens por contagem de caracteres: ~4 chars por token."""
    total = 0
    for m in messages:
        if isinstance(m.content, str):
            total += len(m.content)
        elif isinstance(m.content, list):
            total += sum(len(p.get("text", "")) for p in m.content if isinstance(p, dict))
    return max(1, total // 4)


TOOLS = [
    get_traffic_volume,
    get_channel_performance_ranking,
    get_weekly_trend,
    get_period_comparison,
    get_channel_breakdown_by_category,
    get_channel_demographics,
]

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    # temperature baixa (0.2) -> respostas mais consistentes e tool routing mais
    # deterministico. Valores mais altos geravam flakiness ocasional na bateria de testes
    # (agente as vezes respondia do conhecimento geral em vez de chamar tool).
    _llm = ChatVertexAI(
        model=MODEL_NAME,
        project=settings.gcp_project_id,
        location=settings.vertex_ai_location,
        temperature=0.2,
        max_tokens=2048,
    )

_llm_with_tools = _llm.bind_tools(TOOLS)


# Retry com backoff exponencial em erros transitorios do Vertex AI
# (rate limit, indisponibilidade, timeout). Maximo de 2 retries (3 tentativas no total).
@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    retry=retry_if_exception_type(GoogleAPICallError),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)
def _invoke_llm(messages):
    return _llm_with_tools.invoke(messages)


def agent_node(state: AgentState) -> dict:
    # Trim do historico para evitar crescimento ilimitado.
    # Estrategia "last": preserva as mensagens mais recentes, descarta as mais antigas.
    trimmed = trim_messages(
        state["messages"],
        max_tokens=_MAX_HISTORY_TOKENS,
        strategy="last",
        token_counter=_approx_tokens,
        include_system=False,
        allow_partial=False,
        start_on="human",
    )
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + trimmed
    response = _invoke_llm(messages)
    if hasattr(response, "tool_calls") and response.tool_calls:
        names = [tc["name"] for tc in response.tool_calls]
        logger.info("Tools solicitadas pelo LLM: %s", names)
    else:
        content = response.content
        if isinstance(content, list):
            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
        logger.info("LLM gerou resposta final (%d chars)", len(content))
    return {"messages": [response]}


def should_continue(state: AgentState) -> str:
    last = state["messages"][-1]
    if hasattr(last, "tool_calls") and last.tool_calls:
        return "tools"
    return "end"
