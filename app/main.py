"""Code Sentinel FastAPI application entry point."""

import logging

from fastapi import FastAPI

from .webhook import router as webhook_router

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Code Sentinel",
    description="AI-powered PR code review assistant",
    version="0.1.0",
)

app.include_router(webhook_router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
