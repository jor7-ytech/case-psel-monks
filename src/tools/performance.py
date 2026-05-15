from langchain_core.tools import tool
from google.cloud import bigquery

from src.db.bigquery import run_query

_SQL = """
WITH base AS (
  SELECT
    u.traffic_source,
    COUNT(DISTINCT u.id)         AS total_users,
    COUNT(DISTINCT oi.order_id)  AS total_orders,
    ROUND(SUM(oi.sale_price), 2) AS total_revenue
  FROM `bigquery-public-data.thelook_ecommerce.users` u
  LEFT JOIN `bigquery-public-data.thelook_ecommerce.order_items` oi
         ON u.id = oi.user_id
        AND oi.status NOT IN ('Cancelled', 'Returned')
  WHERE u.created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL @days DAY)
  GROUP BY u.traffic_source
)
SELECT
  traffic_source,
  total_users,
  total_orders,
  total_revenue,
  ROUND(total_revenue / NULLIF(total_users, 0), 2)        AS revenue_per_user,
  ROUND(total_orders * 100.0 / NULLIF(total_users, 0), 2) AS conversion_rate_pct
FROM base
ORDER BY total_revenue DESC
"""


@tool
def get_channel_performance_ranking(days: int = 30) -> list[dict]:
    """Retorna receita, pedidos e taxa de conversão para TODOS os canais, ranqueados por receita.

    Use esta ferramenta para qualquer pergunta que compare canais, identifique o melhor canal,
    pergunte sobre volume geral de tráfego, ou queira saber qual canal lidera em qualquer métrica.
    Exemplos: 'Qual canal trouxe mais usuários?', 'Qual canal tem maior receita?',
    'Compare todos os canais', 'Qual tem melhor conversão?'

    Esta ferramenta consulta TODOS os canais de uma vez. Não chame get_traffic_volume
    separadamente para cada canal — use esta ferramenta.

    Args:
        days: Número de dias passados a incluir. Padrão: 30.
    """
    if days < 1:
        raise ValueError(f"days must be >= 1, got {days}.")
    params = [
        bigquery.ScalarQueryParameter("days", "INT64", days),
    ]
    return run_query(_SQL, params)
