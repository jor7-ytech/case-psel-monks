from langchain_core.tools import tool
from google.cloud import bigquery

from src.core.guardrails import VALID_TRAFFIC_SOURCES
from src.db.bigquery import run_query

_SQL = """
WITH base AS (
  SELECT
    DATE_TRUNC(DATE(u.created_at), WEEK) AS week,
    COUNT(DISTINCT u.id)                  AS new_users,
    ROUND(SUM(oi.sale_price), 2)          AS weekly_revenue
  FROM `bigquery-public-data.thelook_ecommerce.users` u
  LEFT JOIN `bigquery-public-data.thelook_ecommerce.order_items` oi
         ON u.id = oi.user_id
        AND oi.status NOT IN ('Cancelled', 'Returned')
  WHERE u.traffic_source = @source
    AND u.created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL @days DAY)
  GROUP BY week
)
SELECT week, new_users, weekly_revenue
FROM base
ORDER BY week ASC
"""


@tool
def get_weekly_trend(source: str, days: int = 90) -> list[dict]:
    """Retorna novos usuários e receita semana a semana para UM canal de tráfego.

    Use esta ferramenta quando a pergunta for sobre evolução temporal, crescimento ou tendência
    de um canal específico. Exemplos: 'O Organic está crescendo?',
    'Mostre a tendência semanal do Email nos últimos 90 dias.'

    Args:
        source: Nome exato do canal. Deve ser um de:
                Search, Organic, Facebook, Email, Display.
        days: Número de dias passados a incluir. Padrão: 90.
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
