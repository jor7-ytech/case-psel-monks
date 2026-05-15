import logging
import re

from src.core.exceptions import OutOfScopeError

logger = logging.getLogger(__name__)

VALID_TRAFFIC_SOURCES = frozenset({"Search", "Organic", "Facebook", "Email", "Display"})

# Apenas palavras inteiras para evitar falsos positivos em termos comuns do portugues.
# "token" e "secret" sozinhos sao amplos demais. Bloqueados apenas em contexto de credencial.
_BLOCKED_PATTERNS = re.compile(
    r"\b("
    r"password|credential"
    r"|api[_\s]key|auth[_\s]token|bearer[_\s]token|access[_\s]token|secret[_\s]key"
    r"|drop\s+table|delete\s+from|insert\s+into|truncate\s+table"
    r"|bash|shell|exec|subprocess"
    r")\b",
    re.IGNORECASE,
)


def validate_question_scope(question: str) -> None:
    match = _BLOCKED_PATTERNS.search(question)
    if match:
        logger.warning("Blocked question | term=%r | question=%r", match.group(), question)
        raise OutOfScopeError(f"Pergunta contem termo nao permitido: '{match.group()}'.")
