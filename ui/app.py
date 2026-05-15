import logging
import re
import uuid

import streamlit as st

from src.api.deps import ask, extract_answer
from src.core.config import settings
from src.core.debounce import MessageDebouncer
from src.core.exceptions import AgentError, BigQueryError, OutOfScopeError

# Streamlit interpreta "$" como delimitador LaTeX escapa "R$" para renderizar literalmente.
_DOLLAR_ESCAPE = re.compile(r"R\$")


def _md(text: str) -> None:
    st.markdown(_DOLLAR_ESCAPE.sub(r"R\\$", text))


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

_AGENT_NAME = "Analista Junior de Midia"

_PERGUNTAS_SUGERIDAS = [
    "Qual canal trouxe mais receita nos ultimos 30 dias?",
    "O canal Search cresceu em relacao ao mes anterior?",
    "Quais categorias vendem mais via Email?",
    "Mostre a tendencia semanal do Organic nas ultimas 12 semanas",
    "Compare todos os canais por taxa de conversao",
]

st.set_page_config(
    page_title=_AGENT_NAME,
    page_icon="📊",
    layout="centered",
)

st.title(f"📊 {_AGENT_NAME}")
st.caption("Analise de canais de trafego: Search, Organic, Facebook, Email, Display.")

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())

if "history" not in st.session_state:
    st.session_state.history = []

if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

if "request_in_flight" not in st.session_state:
    st.session_state.request_in_flight = False


# cache_resource garante instancia unica do debouncer por processo (evita novo pool Redis a cada rerun)
@st.cache_resource
def _get_debouncer() -> MessageDebouncer:
    return MessageDebouncer(settings.redis_url, ttl_seconds=3)


_debouncer = _get_debouncer()

if not st.session_state.history and not st.session_state.pending_prompt:
    st.markdown(
        "Ola! Sou o **Analista Junior de Midia**. Posso ajudar com analises de desempenho "
        "dos canais de aquisicao. Algumas perguntas pra comecar:"
    )
    cols = st.columns(2)
    for i, sugestao in enumerate(_PERGUNTAS_SUGERIDAS):
        col = cols[i % 2]
        if col.button(sugestao, key=f"sug-{i}", use_container_width=True):
            st.session_state.pending_prompt = sugestao
            st.rerun()

for entry in st.session_state.history:
    with st.chat_message(entry["role"]):
        _md(entry["content"])
        if entry.get("tools"):
            st.caption("Ferramentas usadas: " + ", ".join(f"`{t}`" for t in entry["tools"]))

prompt = st.chat_input("Pergunte sobre seus canais de trafego...")
if st.session_state.pending_prompt and not prompt:
    prompt = st.session_state.pending_prompt
    st.session_state.pending_prompt = None


def _render_metrics(metrics, totals) -> None:
    if metrics is None:
        return
    with st.expander("Metricas e auditoria de custos"):
        st.markdown("**Turno atual**")
        _md(
            f"- Modelo: `{metrics.model}`\n"
            f"- Tempo: {metrics.elapsed_seconds}s\n"
            f"- Chamadas ao LLM: {metrics.llm_calls}\n"
            f"- Tools chamadas: {metrics.tool_calls}\n"
            f"- Tokens: {metrics.total_tokens} "
            f"(input {metrics.input_tokens}, output {metrics.output_tokens})\n"
            f"- Custo: {metrics.cost_usd:.6f} USD (R$ {metrics.cost_brl:.4f})"
        )
        if totals is not None:
            st.markdown("**Acumulado da sessao**")
            _md(
                f"- Turnos: {totals.turns}\n"
                f"- Chamadas ao LLM: {totals.llm_calls}\n"
                f"- Tools chamadas: {totals.tool_calls}\n"
                f"- Tempo total: {totals.elapsed_seconds}s\n"
                f"- Tokens: {totals.total_tokens} "
                f"(input {totals.input_tokens}, output {totals.output_tokens})\n"
                f"- Custo total: {totals.cost_usd:.6f} USD (R$ {totals.cost_brl:.4f})"
            )


if prompt:
    st.session_state.history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    if (
        _debouncer.is_duplicate(st.session_state.session_id, prompt)
        or st.session_state.request_in_flight
    ):
        with st.chat_message("assistant"):
            st.markdown("Aguarde, sua pergunta anterior ainda esta sendo processada.")
            st.session_state.history.append(
                {
                    "role": "assistant",
                    "content": "Aguarde, sua pergunta anterior ainda esta sendo processada.",
                }
            )
    else:
        st.session_state.request_in_flight = True
        metrics = None
        totals = None
        with st.chat_message("assistant"):
            with st.spinner("Analisando..."):
                try:
                    result = ask(prompt, session_id=st.session_state.session_id)
                    answer, tools = extract_answer(result)
                    metrics = result.get("metrics")
                    totals = result.get("session_totals")
                    if not answer:
                        answer = "O agente nao retornou resposta. Tente reformular a pergunta."
                        tools = []
                except OutOfScopeError as exc:
                    answer = f"Pergunta fora do escopo: {exc}"
                    tools = []
                except BigQueryError as exc:
                    answer = f"Erro ao consultar os dados: {exc}"
                    tools = []
                except AgentError as exc:
                    answer = f"Erro no agente: {exc}"
                    tools = []

            _md(answer)
            if tools:
                st.caption("Ferramentas usadas: " + ", ".join(f"`{t}`" for t in tools))
            _render_metrics(metrics, totals)

        st.session_state.request_in_flight = False
        st.session_state.history.append({"role": "assistant", "content": answer, "tools": tools})
