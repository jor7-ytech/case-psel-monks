from langchain_core.tools import tool
from google.cloud import bigquery

from src.core.guardrails import VALID_TRAFFIC_SOURCES
from src.db.bigquery import run_query

# CTE compara periodo recente (@days dias) vs periodo imediatamente anterior
# de mesma duracao. Usa CASE WHEN dentro de agregacao para particionar em uma
# unica passada (mais eficiente que UNION ALL de duas queries).
_SQL = """
WITH base AS (
  SELECT
    DATE(u.created_at) AS dia,
    COALESCE(SUM(oi.sale_price), 0) AS receita,
    COUNT(DISTINCT u.id) AS usuarios,
    COUNT(DISTINCT oi.order_id) AS pedidos
  FROM `bigquery-public-data.thelook_ecommerce.users` u
  LEFT JOIN `bigquery-public-data.thelook_ecommerce.order_items` oi
         ON u.id = oi.user_id
        AND oi.status NOT IN ('Cancelled', 'Returned')
  WHERE u.traffic_source = @source
    AND u.created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL (@days * 2) DAY)
  GROUP BY dia
),
agg AS (
  SELECT
    -- periodo atual: ultimos @days dias
    ROUND(SUM(CASE WHEN dia >= DATE_SUB(CURRENT_DATE(), INTERVAL @days DAY)
                   THEN receita ELSE 0 END), 2) AS atual_receita,
    SUM(CASE WHEN dia >= DATE_SUB(CURRENT_DATE(), INTERVAL @days DAY)
             THEN usuarios ELSE 0 END) AS atual_usuarios,
    SUM(CASE WHEN dia >= DATE_SUB(CURRENT_DATE(), INTERVAL @days DAY)
             THEN pedidos ELSE 0 END) AS atual_pedidos,
    -- periodo anterior: dias entre @days*2 e @days atras
    ROUND(SUM(CASE WHEN dia < DATE_SUB(CURRENT_DATE(), INTERVAL @days DAY)
                   THEN receita ELSE 0 END), 2) AS anterior_receita,
    SUM(CASE WHEN dia < DATE_SUB(CURRENT_DATE(), INTERVAL @days DAY)
             THEN usuarios ELSE 0 END) AS anterior_usuarios,
    SUM(CASE WHEN dia < DATE_SUB(CURRENT_DATE(), INTERVAL @days DAY)
             THEN pedidos ELSE 0 END) AS anterior_pedidos
  FROM base
)
SELECT
  atual_receita, atual_usuarios, atual_pedidos,
  anterior_receita, anterior_usuarios, anterior_pedidos,
  ROUND(SAFE_DIVIDE(atual_receita - anterior_receita, anterior_receita) * 100, 2) AS variacao_receita_pct,
  ROUND(SAFE_DIVIDE(atual_usuarios - anterior_usuarios, anterior_usuarios) * 100, 2) AS variacao_usuarios_pct,
  ROUND(SAFE_DIVIDE(atual_pedidos - anterior_pedidos, anterior_pedidos) * 100, 2) AS variacao_pedidos_pct
FROM agg
"""


@tool
def get_period_comparison(source: str, days: int = 30) -> list[dict]:
    """Compara o periodo recente vs o periodo imediatamente anterior para UM canal.

    Use esta ferramenta quando a pergunta envolver crescimento, queda ou comparacao
    temporal: "como o Search foi em relacao ao mes anterior?", "o Email caiu?",
    "Facebook esta crescendo?", "compare receita atual com periodo anterior".

    Retorna receita, usuarios e pedidos do periodo atual (ultimos N dias) E do
    periodo anterior (N dias antes desses), com a variacao percentual de cada
    metrica. Por exemplo, com days=30 compara o ultimo mes contra o mes anterior.

    Args:
        source: Nome exato do canal. Deve ser um de:
                Search, Organic, Facebook, Email, Display.
        days: Duracao de cada periodo em dias. Default: 30 (compara mes contra mes).
              Use 7 para semana contra semana, 90 para trimestre contra trimestre.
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
