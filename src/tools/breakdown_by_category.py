from langchain_core.tools import tool
from google.cloud import bigquery

from src.core.guardrails import VALID_TRAFFIC_SOURCES
from src.db.bigquery import run_query

# Top 10 categorias por receita de UM canal especifico nos ultimos N dias.
# Junta users -> order_items -> products. Filtra pedidos validos
# (NOT IN Cancelled/Returned) e usuarios adquiridos no periodo.
_SQL = """
SELECT
  p.category,
  COUNT(DISTINCT oi.order_id)              AS pedidos,
  ROUND(SUM(oi.sale_price), 2)             AS receita,
  ROUND(AVG(oi.sale_price), 2)             AS ticket_medio,
  ROUND(SUM(oi.sale_price) * 100.0 /
    SUM(SUM(oi.sale_price)) OVER (), 2)    AS pct_da_receita_do_canal
FROM `bigquery-public-data.thelook_ecommerce.users` u
INNER JOIN `bigquery-public-data.thelook_ecommerce.order_items` oi
        ON u.id = oi.user_id
       AND oi.status NOT IN ('Cancelled', 'Returned')
INNER JOIN `bigquery-public-data.thelook_ecommerce.products` p
        ON oi.product_id = p.id
WHERE u.traffic_source = @source
  AND u.created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL @days DAY)
  AND p.category IS NOT NULL
GROUP BY p.category
ORDER BY receita DESC
LIMIT 10
"""


@tool
def get_channel_breakdown_by_category(source: str, days: int = 30) -> list[dict]:
    """Top 10 categorias de produto que mais geraram receita para UM canal.

    Use esta ferramenta para entender O QUE esta vendendo em cada canal:
    "Quais categorias vendem mais via Email?", "O que o Search converte?",
    "Em que produtos o Facebook esta forte?". Retorna cada categoria com:
    pedidos, receita, ticket medio e % da receita total do canal.

    Args:
        source: Nome exato do canal. Deve ser um de:
                Search, Organic, Facebook, Email, Display.
        days: Janela de dias. Default: 30.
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
