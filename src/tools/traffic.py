from langchain_core.tools import tool
from google.cloud import bigquery

from src.core.guardrails import VALID_TRAFFIC_SOURCES
from src.db.bigquery import run_query

_SQL = """
SELECT
  traffic_source,
  COUNT(DISTINCT id)    AS total_users,
  DATE(MIN(created_at)) AS period_start,
  DATE(MAX(created_at)) AS period_end
FROM `bigquery-public-data.thelook_ecommerce.users`
WHERE traffic_source = @source
  AND created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL @days DAY)
GROUP BY traffic_source
"""


@tool
def get_traffic_volume(source: str, days: int = 30) -> list[dict]:
    """Retorna o total de usuários adquiridos por UM único canal de tráfego.

    Use esta ferramenta SOMENTE quando a pergunta for sobre um canal específico e isolado,
    por exemplo: 'Quantos usuários vieram do Facebook nos últimos 90 dias?'

    NÃO use esta ferramenta para comparar canais ou identificar o melhor canal.
    Para comparações entre canais, use get_channel_performance_ranking.

    Args:
        source: Nome exato do canal. Deve ser um de:
                Search, Organic, Facebook, Email, Display.
        days: Número de dias passados a incluir. Padrão: 30.
    """
    if source not in VALID_TRAFFIC_SOURCES:
        raise ValueError(
            f"Invalid traffic source '{source}'. "
            f"Must be one of: {', '.join(sorted(VALID_TRAFFIC_SOURCES))}."
        )
    if days < 1:
        raise ValueError(f"days must be >= 1, got {days}.")
    params = [
        bigquery.ScalarQueryParameter("source", "STRING", source),
        bigquery.ScalarQueryParameter("days", "INT64", days),
    ]
    return run_query(_SQL, params)
