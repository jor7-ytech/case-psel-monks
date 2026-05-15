from fastapi import APIRouter, HTTPException, status

from src.api.deps import ask, extract_answer
from src.core.exceptions import AgentError, BigQueryError, OutOfScopeError
from src.schemas.models import (
    QueryRequest,
    QueryResponse,
    RunMetricsModel,
    SessionTotalsModel,
)

router = APIRouter()


@router.get("/health", status_code=status.HTTP_200_OK)
def health() -> dict:
    return {"status": "ok"}


@router.post("/query", response_model=QueryResponse, status_code=status.HTTP_200_OK)
def query(request: QueryRequest) -> QueryResponse:
    try:
        result = ask(request.question, session_id=request.session_id)
    except OutOfScopeError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    except BigQueryError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))
    except AgentError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))

    answer, tool_calls = extract_answer(result)

    if not answer:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Agente nao retornou resposta.",
        )

    metrics = result.get("metrics")
    totals = result.get("session_totals")
    return QueryResponse(
        answer=answer,
        tool_calls=tool_calls,
        metrics=RunMetricsModel(**metrics.as_dict()) if metrics else None,
        session_totals=SessionTotalsModel(**totals.as_dict()) if totals else None,
    )
