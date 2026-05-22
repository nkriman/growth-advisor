"""Calibration -- how far can the L3 judge be trusted?

L3 is the soft layer: an LLM rubric judge. A judge is only as good as its
agreement with human judgment. This script runs the judge against a small gold
set hand-rated by the project author (a stand-in for a panel of human raters)
and reports how closely the judge's overall score tracks those ratings.

The point is not a perfect score -- it is an honest number. A reader should
know exactly how much weight an individual L3 score can bear.

    python -m evals.calibrate
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evals.judge import judge

_GOLD = Path(__file__).resolve().parent / "calibration_set.json"
_AGREEMENT_BAND = 0.2  # judge within +/-0.2 of the human rating == "agrees"


def _grade(item: dict) -> dict:
    rep = judge(item["question"], item["answer"])
    return {
        "id": item["id"],
        "gold_overall": item["gold_overall"],
        "judge_overall": rep.overall,
        "dimensions": {k: d["score"] for k, d in rep.dimensions.items()},
    }


def main() -> None:
    gold = json.loads(_GOLD.read_text())
    print(f"calibrating the L3 rubric judge against {len(gold)} hand-rated examples...\n")
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(_grade, gold))

    rule = "=" * 70
    print(rule)
    print(f"{'case':<26}{'gold':<10}{'judge':<10}{'|error|'}")
    print(rule)
    errors = []
    for r in sorted(rows, key=lambda x: x["id"]):
        err = abs(r["gold_overall"] - r["judge_overall"])
        errors.append(err)
        print(f"  {r['id']:<24}{r['gold_overall']:<10.2f}{r['judge_overall']:<10.2f}{err:.2f}")

    mae = sum(errors) / len(errors)
    agree = sum(e <= _AGREEMENT_BAND for e in errors) / len(errors)
    print(rule)
    print("JUDGE RELIABILITY (overall advice score)")
    print(rule)
    print(f"  mean absolute error      : {mae:.3f}")
    print(f"  agreement within +/-{_AGREEMENT_BAND}  : {agree:.0%}")
    print(
        "\n  Read this as: how much to trust an individual L3 score. The headline\n"
        "  un-cheatable metrics are trajectory, L1 and L2 -- L3 is a calibrated\n"
        "  soft signal.\n"
    )

    out = Path(__file__).resolve().parent / "results" / "calibration.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(
        {"mae": round(mae, 3), "agreement": round(agree, 3), "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
