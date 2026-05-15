from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    gcp_project_id: str
    vertex_ai_location: str = "global"
    bq_query_timeout_seconds: int = 30
    redis_url: str = "redis://localhost:6379"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
