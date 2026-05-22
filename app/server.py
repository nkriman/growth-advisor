"""FastAPI server for the Growth Advisor demo.

Two surfaces, one page:
  - Live    -- chat with the agent; every turn is graded live by L1/L2/L3.
  - Eval Suite -- the offline golden-suite, calibration and retrodiction results.

The /api/chat endpoint runs the exact same harness.grade() the offline suite
uses, so the live evaluation panel and the suite are measuring the same thing.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from evals.harness import arun_and_grade

_ROOT = Path(__file__).resolve().parent
_STATIC = _ROOT / "static"
_RESULTS = _ROOT.parent / "evals" / "results"
_CASES = _ROOT.parent / "evals" / "cases"

# A public URL needs a shared password so the Anthropic key is not burned by
# strangers. Set GROWTH_ADVISOR_PASSWORD in the environment to change it.
_PASSWORD = os.environ.get("GROWTH_ADVISOR_PASSWORD", "revenuecat")

app = FastAPI(title="Growth Advisor")


class ChatRequest(BaseModel):
    question: str
    password: str = ""


class PromoteRequest(BaseModel):
    question: str
    password: str = ""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (_STATIC / "index.html").read_text()


@app.post("/api/chat")
async def chat(req: ChatRequest) -> dict:
    if req.password != _PASSWORD:
        raise HTTPException(status_code=401, detail="Incorrect password.")
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Empty question.")
    graded = await arun_and_grade(req.question.strip())
    return asdict(graded)


@app.post("/api/promote")
def promote(req: PromoteRequest) -> dict:
    """Promote a live question into a permanent golden test case.

    This is the eval flywheel: a conversation a reviewer found interesting
    becomes a regression case the suite runs forever after. Cases need no
    authored answer key -- L1/L2 grade against real data, L3 against the
    rubric -- so a question is all that has to be saved.
    """
    if req.password != _PASSWORD:
        raise HTTPException(status_code=401, detail="Incorrect password.")
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Empty question.")
    slug = re.sub(r"[^a-z0-9]+", "_", question.lower())[:40].strip("_")
    case = {
        "id": f"promoted_{slug}",
        "type": "promoted",
        "category": "",
        "question": question,
        "notes": "Promoted from a live conversation.",
    }
    _CASES.mkdir(exist_ok=True)
    name = f"promoted_{int(time.time())}.json"
    (_CASES / name).write_text(json.dumps(case, indent=2))
    return {"saved": name}


@app.get("/api/evals")
def evals() -> dict:
    def _load(name: str):
        path = _RESULTS / name
        return json.loads(path.read_text()) if path.exists() else None

    return {
        "suite": _load("latest.json"),
        "calibration": _load("calibration.json"),
        "retrodiction": _load("retrodiction.json"),
    }
