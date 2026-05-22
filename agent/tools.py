"""Tools the Growth Advisor agent calls to research real, public data.

Tools read directly from the dated snapshot in data/snapshot/:
  - app_store/*.json  -- real competitor subscription pricing
  - sosa/benchmarks.json -- real RevenueCat State of Subscription Apps benchmarks

The snapshot is real (collected from official sources) and committed with
per-record source URLs, so every claim the agent makes is auditable.
"""
from __future__ import annotations

import json
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_APP_DIR = _ROOT / "data" / "snapshot" / "app_store"
_SOSA_PATH = _ROOT / "data" / "snapshot" / "sosa" / "benchmarks.json"

# --- load app-store snapshot -------------------------------------------------
_CATEGORIES: dict[str, list] = {}   # category name -> [app, ...]
_APPS: dict[str, dict] = {}         # app_id -> app (category injected)

for _path in sorted(_APP_DIR.glob("*.json")):
    _data = json.loads(_path.read_text())
    _cat = _data["category"]
    _list = []
    for _a in _data["apps"]:
        _a.setdefault("data_confidence", "high")
        _a["category"] = _cat
        _list.append(_a)
        _APPS[_a["app_id"]] = _a
    _CATEGORIES[_cat] = _list

# --- load SOSA snapshot ------------------------------------------------------
_SOSA = json.loads(_SOSA_PATH.read_text())

# Retrodiction support: restrict which SOSA editions are visible to the agent.
_allowed_editions: set[str] | None = None


def set_allowed_sosa_editions(editions: list[str] | None) -> None:
    """Restrict SOSA editions the agent can see (used by the retrodiction eval)."""
    global _allowed_editions
    _allowed_editions = set(editions) if editions else None


# --- tool schemas ------------------------------------------------------------
TOOLS = [
    {
        "name": "search_apps",
        "description": (
            "Find competitor apps in a category. Returns app names, IDs and "
            "developers. Pass an ID to get_app_listing for that app's pricing."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": "App category, e.g. 'meditation' or 'language learning'.",
                }
            },
            "required": ["category"],
        },
    },
    {
        "name": "get_app_listing",
        "description": (
            "Get real subscription products, prices, free-trial terms and "
            "notes for one app. Use an app_id returned by search_apps."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "app_id": {
                    "type": "string",
                    "description": "The app's ID, e.g. 'calm'.",
                }
            },
            "required": ["app_id"],
        },
    },
    {
        "name": "get_sosa_benchmark",
        "description": (
            "Get real industry benchmarks from RevenueCat's State of "
            "Subscription Apps (SOSA) report -- trial conversion, churn, "
            "retention, revenue-per-install and more. Optionally filter by a "
            "topic keyword (e.g. 'trial', 'churn', 'paywall')."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "description": "Optional keyword filter, e.g. 'trial' or 'churn'.",
                },
                "edition": {
                    "type": "string",
                    "description": "Report edition/year, e.g. '2026'. Defaults to the latest.",
                },
            },
            "required": [],
        },
    },
]


# --- tool implementations ----------------------------------------------------
def search_apps(category: str) -> dict:
    cat = (category or "").lower().strip()
    match = None
    for name in _CATEGORIES:
        if cat == name or cat in name or name in cat:
            match = name
            break
    if not match:
        return {
            "category": category,
            "apps": [],
            "available_categories": sorted(_CATEGORIES),
        }
    return {
        "category": match,
        "apps": [
            {
                "app_id": a["app_id"],
                "name": a["name"],
                "developer": a["developer"],
            }
            for a in _CATEGORIES[match]
        ],
    }


def get_app_listing(app_id: str) -> dict:
    app = _APPS.get(app_id)
    if not app:
        return {"error": f"No app with id '{app_id}'. Valid ids: {sorted(_APPS)}"}
    return app


def get_sosa_benchmark(topic: str | None = None, edition: str | None = None) -> dict:
    editions = _SOSA["editions"]
    edition = str(edition) if edition else _latest_edition()
    if _allowed_editions is not None and edition not in _allowed_editions:
        return {
            "error": f"SOSA edition '{edition}' is not available. "
            f"Available: {sorted(_allowed_editions)}"
        }
    ed = editions.get(edition)
    if not ed:
        return {"error": f"No SOSA edition '{edition}'. Available: {sorted(editions)}"}
    benchmarks = ed["benchmarks"]
    if topic:
        t = topic.lower()
        benchmarks = [
            b
            for b in benchmarks
            if t in b["metric"].lower()
            or t in b["segment"].lower()
            or t in b.get("note", "").lower()
        ]
    return {
        "report": _SOSA["report"],
        "edition": edition,
        "dataset": ed["dataset"],
        "benchmarks": benchmarks,
    }


def _latest_edition() -> str:
    visible = _SOSA["editions"]
    if _allowed_editions is not None:
        visible = {k: v for k, v in visible.items() if k in _allowed_editions}
    return max(visible) if visible else max(_SOSA["editions"])


_DISPATCH = {
    "search_apps": search_apps,
    "get_app_listing": get_app_listing,
    "get_sosa_benchmark": get_sosa_benchmark,
}


def run_tool(name: str, tool_input: dict) -> dict:
    fn = _DISPATCH.get(name)
    if not fn:
        return {"error": f"Unknown tool '{name}'"}
    return fn(**tool_input)


# --- snapshot accessors (used by the eval harness) ---------------------------
def snapshot_date() -> str:
    return "2026-05-21"


def all_apps() -> dict[str, dict]:
    return _APPS


def all_categories() -> dict[str, list]:
    return _CATEGORIES


def sosa_data() -> dict:
    return _SOSA
