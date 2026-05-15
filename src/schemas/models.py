from pydantic import BaseModel, Field


class RunMetricsModel(BaseModel):
    model: str
    elapsed_seconds: float
    llm_calls: int
    tool_calls: int
    tools_used: list[str]
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost_usd: float
    cost_brl: float


class SessionTotalsModel(BaseModel):
    session_id: str
    turns: int
    llm_calls: int
    tool_calls: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    elapsed_seconds: float
    cost_usd: float
    cost_brl: float


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    session_id: str | None = Field(default=None, max_length=128)


class QueryResponse(BaseModel):
    answer: str
    tool_calls: list[str] = Field(default_factory=list)
    metrics: RunMetricsModel | None = None
    session_totals: SessionTotalsModel | None = None
