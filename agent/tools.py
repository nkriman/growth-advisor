"""Tools the Growth Advisor agent calls to research real competitor data.

Tools read directly from the dated public-data snapshot in data/snapshot/.
The snapshot is real (collected from official sources) and committed with
per-app source URLs, so any claim the agent makes is auditable.
"""
from __future__ import annotations

import json
from pathlib import Path

_DATA = (
    Path(__file__).resolve().parent.parent
    / "data" / "snapshot" / "app_store" / "meditation.json"
)

with open(_DATA) as _f:
    _SNAPSHOT = json.load(_f)

_APPS = {a["app_id"]: a for a in _SNAPSHOT["apps"]}


TOOLS = [
    {
        "name": "search_apps",
        "description": (
            "Find competitor apps in a category. Returns app names and IDs. "
            "Pass an ID to get_app_listing to retrieve that app's pricing."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": "App category to search, e.g. 'meditation'.",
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
]


def search_apps(category: str) -> dict:
    cat = (category or "").lower()
    known = _SNAPSHOT["category"]
    if cat and cat not in known and known not in cat:
        return {
            "category": category,
            "apps": [],
            "note": f"No snapshot data for '{category}'. Available category: '{known}'.",
        }
    return {
        "category": known,
        "apps": [
            {"app_id": a["app_id"], "name": a["name"], "developer": a["developer"]}
            for a in _SNAPSHOT["apps"]
        ],
    }


def get_app_listing(app_id: str) -> dict:
    app = _APPS.get(app_id)
    if not app:
        return {"error": f"No app with id '{app_id}'. Valid ids: {sorted(_APPS)}"}
    return app


_DISPATCH = {"search_apps": search_apps, "get_app_listing": get_app_listing}


def run_tool(name: str, tool_input: dict) -> dict:
    fn = _DISPATCH.get(name)
    if not fn:
        return {"error": f"Unknown tool '{name}'"}
    return fn(**tool_input)


def snapshot_date() -> str:
    return _SNAPSHOT["snapshot_date"]
