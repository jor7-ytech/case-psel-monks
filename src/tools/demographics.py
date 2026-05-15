from langchain_core.tools import tool
from google.cloud import bigquery

from src.core.guardrails import VALID_TRAFFIC_SOURCES
from src.db.bigquery import run_query

# Mapeamento da dimensao para a expressao SQL do GROUP BY.
# Whitelist obrigatoria: nunca interpolar input do usuario direto em SQL.
_DIMENSAO_SQL = {
    "gender": "u.gender",
    "country": "u.country",
    "age_group": """CASE
        WHEN u.age < 18 THEN '< 18'
        WHEN u.age BETWEEN 18 AND 24 THEN '18-24'
        WHEN u.age BETWEEN 25 AND 34 THEN '25-34'
        WHEN u.age BETWEEN 35 AND 44 THEN '35-44'
        WHEN u.age BETWEEN 45 AND 54 THEN '45-54'
        WHEN u.age >= 55 THEN '55+'
        ELSE 'desconhecido' END""",
}


def _build_sql(dimensao: str) -> str:
    expr = _DIMENSAO_SQL[dimensao]
    return f"""
SELECT
  {expr}                                                    AS valor,
  COUNT(DISTINCT u.id)                                      AS usuarios,
  COUNT(DISTINCT oi.order_id)                               AS pedidos,
  ROUND(SUM(oi.sale_price), 2)                              AS receita,
  ROUND(AVG(oi.sale_price), 2)                              AS ticket_medio,
  ROUND(COUNT(DISTINCT u.id) * 100.0
        / SUM(COUNT(DISTINCT u.id)) OVER (), 2)             AS pct_usuarios_do_canal,
  ROUND(SUM(oi.sale_price) * 100.0
        / NULLIF(SUM(SUM(oi.sale_price)) OVER (), 0), 2)    AS pct_receita_do_canal
FROM `bigquery-public-data.thelook_ecommerce.users` u
LEFT JOIN `bigquery-public-data.thelook_ecommerce.order_items` oi
       ON u.id = oi.user_id
      AND oi.status NOT IN ('Cancelled', 'Returned')
WHERE u.traffic_source = @source
  AND u.created_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL @days DAY)
GROUP BY valor
HAVING valor IS NOT NULL
ORDER BY usuarios DESC
LIMIT 15
"""


@tool
def get_channel_demographics(source: str, days: int = 30, by: str = "gender") -> list[dict]:
    """Quebra os usuarios e a receita de UM canal por dimensao demografica.

    Use esta ferramenta quando a pergunta envolver perfil de publico:
    "qual o genero do publico do Email?", "de que pais vem o Search?",
    "qual faixa etaria converte melhor no Facebook?", "perfil demografico
    do canal X".

    Args:
        source: Nome exato do canal (Search, Organic, Facebook, Email, Display).
        days: Janela em dias. Default: 30.
        by: Dimensao para quebrar. Um de:
            - 'gender'    -> agrupa por F/M
            - 'country'   -> agrupa por pais do usuario
            - 'age_group' -> agrupa em faixas: <18, 18-24, 25-34, 35-44, 45-54, 55+
    """
    if source not in VALID_TRAFFIC_SOURCES:
        raise ValueError(
            f"Invalid traffic source '{source}'. "
            f"Must be one of: {', '.join(sorted(VALID_TRAFFIC_SOURCES))}."
        )
    if days < 1:
        raise ValueError(f"days must be >= 1, got {days}.")
    if by not in _DIMENSAO_SQL:
        raise ValueError(
            f"Invalid 'by' dimension '{by}'. "
            f"Must be one of: {', '.join(sorted(_DIMENSAO_SQL))}."
        )
    sql = _build_sql(by)
    params = [
        bigquery.ScalarQueryParameter("source", "STRING", source),
        bigquery.ScalarQueryParameter("days", "INT64", days),
    ]
    return run_query(sql, params)
