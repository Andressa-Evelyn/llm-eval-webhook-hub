from fastapi import FastAPI

from app.routers import health, webhooks

app = FastAPI(title="LLM Eval Webhook Hub")
app.include_router(health.router)
app.include_router(webhooks.router)
