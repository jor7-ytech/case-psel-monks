"""Tabela de precos dos modelos Vertex AI usados no projeto.

Valores em USD por 1 milhao de tokens conforme tabela publica do Vertex AI.
"""

# Cotacao aproximada USD para BRL.
# Para producao real, integrar com uma API de cambio (ex: Banco Central).
USD_TO_BRL = 5.0

MODEL_PRICING: dict[str, dict[str, float]] = {
    "gemini-3.1-flash-lite": {"input": 0.25, "output": 1.50},
    "gemini-3-flash-preview": {"input": 0.30, "output": 2.50},
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pricing = MODEL_PRICING.get(model)
    if not pricing:
        return 0.0
    return (input_tokens * pricing["input"] + output_tokens * pricing["output"]) / 1_000_000


def cost_brl(model: str, input_tokens: int, output_tokens: int) -> float:
    return cost_usd(model, input_tokens, output_tokens) * USD_TO_BRL
