"""Calibration -- how far can the L3 judge be trusted?

L3 is the soft layer: an LLM judge. A judge is only as good as its agreement
with human judgment. This script runs the judge against a small gold set that
was hand-rated by the project author (a stand-in for a panel of human raters)
and reports how closely the judge tracks those ratings.

The point is not a perfect score -- it is an honest number. A reader of the
demo should know exactly how much weight the L3 layer can bear.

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
        "gold_quality": item["gold_quality"],
        "gold_calibration": item["gold_calibration"],
        "judge_quality": rep.quality,
        "judge_calibration": rep.calibration,
    }


def _mae(rows: list[dict], gold_key: str, judge_key: str) -> float:
    return round(sum(abs(r[gold_key] - r[judge_key]) for r in rows) / len(rows), 3)


def _agreement(rows: list[dict], gold_key: str, judge_key: str) -> float:
    hits = sum(abs(r[gold_key] - r[judge_key]) <= _AGREEMENT_BAND for r in rows)
    return round(hits / len(rows), 3)


def main() -> None:
    gold = json.loads(_GOLD.read_text())
    print(f"calibrating L3 judge against {len(gold)} hand-rated examples...\n")
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(_grade, gold))

    rule = "=" * 76
    print(rule)
    print(f"{'case':<24}{'quality (gold/judge)':<26}{'calibration (gold/judge)':<26}")
    print(rule)
    for r in sorted(rows, key=lambda x: x["id"]):
        q = f"{r['gold_quality']:.2f} / {r['judge_quality']:.2f}"
        c = f"{r['gold_calibration']:.2f} / {r['judge_calibration']:.2f}"
        print(f"  {r['id']:<22}{q:<26}{c:<26}")

    print(rule)
    print("JUDGE RELIABILITY")
    print(rule)
    print(f"  quality      -- mean abs error {_mae(rows, 'gold_quality', 'judge_quality'):.3f}"
          f"   agreement within +/-{_AGREEMENT_BAND}: "
          f"{_agreement(rows, 'gold_quality', 'judge_quality'):.0%}")
    print(f"  calibration  -- mean abs error {_mae(rows, 'gold_calibration', 'judge_calibration'):.3f}"
          f"   agreement within +/-{_AGREEMENT_BAND}: "
          f"{_agreement(rows, 'gold_calibration', 'judge_calibration'):.0%}")
    print(
        "\n  Read this as: how much to trust an individual L3 score. The headline\n"
        "  un-cheatable metrics are L1 and L2 -- L3 is a calibrated soft signal.\n"
    )

    out = Path(__file__).resolve().parent / "results" / "calibration.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"rows": rows}, indent=2))


if __name__ == "__main__":
    main()
