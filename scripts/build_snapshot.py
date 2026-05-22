"""Validate and report the provenance of the public-data snapshot.

The snapshot in data/snapshot/ was assembled once from public sources -- App
Store / Play Store listings and RevenueCat's published State of Subscription
Apps reports. It is committed, not fetched live, so the demo is stable and
auditable: every record carries the source URLs it came from.

This script does NOT scrape (a live scraper would be fragile and is not the
point -- the value is that the numbers are real, not that fetching is live).
It validates the snapshot's structure and prints a provenance report so anyone
can see, and re-verify, where each figure came from.

    python -m scripts.build_snapshot
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_APP_DIR = _ROOT / "data" / "snapshot" / "app_store"
_SOSA = _ROOT / "data" / "snapshot" / "sosa" / "benchmarks.json"


def main() -> None:
    issues: list[str] = []
    rule = "=" * 74
    print(rule)
    print("PUBLIC-DATA SNAPSHOT -- PROVENANCE REPORT")
    print("Committed, not fetched live. Every record cites public sources, so the")
    print("data -- and therefore the agent's answers -- are auditable.")
    print(rule)

    for path in sorted(_APP_DIR.glob("*.json")):
        data = json.loads(path.read_text())
        print(f"\n[{data['category']}]  snapshot {data['snapshot_date']}  "
              f"({len(data['apps'])} apps)")
        for app in data["apps"]:
            srcs = app.get("sources", [])
            if not srcs:
                issues.append(f"{app['app_id']}: no sources")
            print(f"  - {app['name']:<32} {len(app.get('subscriptions', []))} plans"
                  f"   {len(srcs)} source(s)")
            for s in srcs:
                print(f"      {s}")

    sosa = json.loads(_SOSA.read_text())
    print(f"\n[SOSA benchmarks]")
    for year, edition in sosa["editions"].items():
        srcs = edition.get("sources", [])
        if not srcs:
            issues.append(f"SOSA {year}: no sources")
        print(f"  - {year}: {len(edition['benchmarks'])} benchmarks   {len(srcs)} source(s)")
        for s in srcs:
            print(f"      {s}")

    print(f"\n{rule}")
    if issues:
        for i in issues:
            print(f"ISSUE: {i}")
        sys.exit(1)
    print("All records carry sources. Snapshot is auditable.")


if __name__ == "__main__":
    main()
