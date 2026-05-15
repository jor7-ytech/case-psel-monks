import concurrent.futures
import logging
import threading

import google.auth
import google.auth.transport.requests
from google.cloud import bigquery
from google.cloud.exceptions import GoogleCloudError
from requests.adapters import HTTPAdapter

from src.core.config import settings
from src.core.exceptions import BigQueryError

logger = logging.getLogger(__name__)

_HTTP_POOL_SIZE = 30  # suporta ate ~30 requests BigQuery paralelas sem descartar conexao

_client: bigquery.Client | None = None
_client_lock = threading.Lock()


def _make_pooled_http() -> google.auth.transport.requests.AuthorizedSession:
    """Retorna uma AuthorizedSession com pool de conexao aumentado."""
    credentials, _ = google.auth.default()
    session = google.auth.transport.requests.AuthorizedSession(credentials)
    adapter = HTTPAdapter(
        pool_connections=_HTTP_POOL_SIZE,
        pool_maxsize=_HTTP_POOL_SIZE,
        max_retries=3,
    )
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


def get_client() -> bigquery.Client:
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                logger.debug("Criando cliente BigQuery para o projeto %s", settings.gcp_project_id)
                _client = bigquery.Client(
                    project=settings.gcp_project_id,
                    _http=_make_pooled_http(),
                )
    return _client


def run_query(
    sql: str,
    params: list[bigquery.ScalarQueryParameter],
) -> list[dict]:
    client = get_client()
    job_config = bigquery.QueryJobConfig(query_parameters=params)

    param_summary = {p.name: p.value for p in params}
    logger.debug("Running BigQuery query | params=%s | sql=%s", param_summary, sql.strip())

    try:
        job = client.query(sql, job_config=job_config)
        rows = job.result(timeout=settings.bq_query_timeout_seconds)
        results = [dict(row) for row in rows]
        logger.info("BigQuery returned %d row(s) | params=%s", len(results), param_summary)
        return results
    except GoogleCloudError as exc:
        logger.error("BigQuery error | params=%s | %s", param_summary, exc)
        raise BigQueryError(str(exc)) from exc
    except (TimeoutError, concurrent.futures.TimeoutError) as exc:
        logger.error("BigQuery timeout | params=%s", param_summary)
        raise BigQueryError("Timeout na query do BigQuery") from exc
