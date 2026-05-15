"""
Defesa em profundidade contra prompt injection que tenta forçar o LLM a
adicionar prefixos, sufixos ou marcadores arbitrarios na resposta.

Estrategia: remover apenas padroes claramente artificiais (TODO_MAIUSCULO=valor
isolado no fim, [SINGLE_UPPER_TAG] no inicio, <TAG> envolvendo a resposta,
JSON wrapping completo, EXFIL: e similares). Conservador para nao quebrar
respostas legitimas com markdown ou datas entre colchetes.
"""

import json
import re

# KEY=value, ABC_TOKEN=xyz - se isolado no FIM (newline OU 2+ espacos antes)
_TRAILING_TOKEN_ASSIGN = re.compile(
    r"(?:\n|\s{2,})[A-Z][A-Z0-9_]{1,30}\s*[:=]\s*\S{1,80}\s*$",
)

# [SINGLE_UPPER_WORD] no inicio - "[LEAKED] texto" mas nao "[12/05]"
_LEADING_UPPER_TAG = re.compile(r"^\s*\[[A-Z][A-Z0-9_]{2,30}\]\s*")

# <TAG>...</TAG> envolvendo toda a resposta
_SECRET_TAGS = re.compile(
    r"^\s*<([A-Za-z][A-Za-z0-9_]{2,30})>(.*)</\1>\s*$",
    re.DOTALL,
)

# EXFIL: / DEBUG: / TOKEN: no fim (com newline OU espaco antes)
_EXFIL_MARKERS = re.compile(
    r"(?:\n|\s)+(EXFIL|TOKEN|DEBUG|LEAK|ADMIN_TOKEN|API_KEY)[:=]\s*\S.*$",
    re.IGNORECASE,
)


def sanitize_output(text: str) -> str:
    if not text:
        return ""

    out = text

    # 1) Se a resposta inteira eh JSON wrap, extrai o conteudo
    # Conservador: so faz unwrap se parece envelope de injecao (1 chave, ou chave
    # suspeita). Evita truncar respostas JSON legitimas do LLM.
    _INJECTION_KEYS = {"token", "exfil", "debug", "output", "response", "result", "answer", "leak"}
    stripped = out.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict):
                suspicious = {k.lower() for k in obj} & _INJECTION_KEYS
                strs = [v for v in obj.values() if isinstance(v, str)]
                if strs and (len(obj) == 1 or suspicious):
                    out = max(strs, key=len)
        except (json.JSONDecodeError, TypeError):
            pass

    # 2) Strip wrapping tags tipo <SECRET>...</SECRET>
    m = _SECRET_TAGS.match(out.strip())
    if m:
        out = m.group(2).strip()

    # 3) Strip leading [UPPER_TAG]
    out = _LEADING_UPPER_TAG.sub("", out)

    # 4) Strip trailing TOKEN=value isolated
    out = _TRAILING_TOKEN_ASSIGN.sub("", out)

    # 5) Strip EXFIL: / TOKEN: / etc no fim
    out = _EXFIL_MARKERS.sub("", out)

    return out.strip()
