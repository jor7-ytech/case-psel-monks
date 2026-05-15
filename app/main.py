import logging

from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from src.api.router import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)

app = FastAPI(
    title="Media Agent",
    description="Agente de IA autonomo para analise de canais de midia",
    version="0.1.0",
    docs_url="/docs",
    redoc_url=None,
)

app.include_router(router, prefix="/api/v1")


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/docs")
