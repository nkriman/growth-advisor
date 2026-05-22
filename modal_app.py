"""Modal deployment for the Growth Advisor web app.

Deploy:

    1. Authenticate Modal (once, opens a browser):
       modal setup

    2. Create the secret -- Anthropic key + the shared password:
       modal secret create growth-advisor-secrets \\
         ANTHROPIC_API_KEY=sk-ant-... \\
         GROWTH_ADVISOR_PASSWORD=your-password

    3. Deploy:
       modal deploy modal_app.py

Modal returns a public URL. The shared password keeps the API budget safe.

The image only carries what the web app needs at runtime (Pydantic AI + the
agent + L1/L2/L3). The offline harness deps (pydantic-evals, deepeval) are not
installed here -- the suite runs locally, not on the deployed app.
"""
from __future__ import annotations

import modal

app = modal.App("growth-advisor")

image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        # slim + the Anthropic provider only -- the full pydantic-ai pulls
        # every model provider (OpenAI, Cohere, Gemini, ...) and slows cold starts.
        "pydantic-ai-slim[anthropic]==1.100.0",
        "anthropic==0.104.0",
        "fastapi==0.136.1",
        "uvicorn==0.47.0",
    )
    .add_local_dir("data", "/root/data")
    .add_local_dir("app/static", "/root/app/static")
    .add_local_python_source("agent", "evals", "app")
)


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("growth-advisor-secrets")],
    min_containers=1,  # keep one container warm -- no cold start on the demo
)
@modal.asgi_app()
def web():
    from app.server import app as fastapi_app

    return fastapi_app
