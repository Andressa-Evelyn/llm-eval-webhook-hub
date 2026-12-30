from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from app.routers import evaluations, health, webhooks

app = FastAPI(title="LLM Eval Webhook Hub")
app.include_router(health.router)
app.include_router(webhooks.router)
app.include_router(evaluations.router)

Instrumentator().instrument(app).expose(app)
