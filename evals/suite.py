"""Golden-suite runner -- the evaluation harness, built on pydantic_evals.

Builds a pydantic_evals Dataset from the golden cases, runs the agent on each
(concurrently), grades every case through L1 + L2 + L3, prints the framework
report, then saves a detailed run and diffs against the previous one.

    python -m evals.suite [--limit N] [--type TYPE] [--concurrency N]
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from pydantic_evals import Case, Dataset

from evals.evaluators import AdviceQuality, FactualGrounding, LogicalValidity, Trajectory
from evals.harness import arun_and_grade

_ROOT = Path(__file__).resolve().parent
_CASE_DIR = _ROOT / "cases"
_RESULTS = _ROOT / "results"


def load_cases() -> list[dict]:
    cases = json.loads((_CASE_DIR / "cases.json").read_text())
    for path in sorted(_CASE_DIR.glob("*.json")):
        if path.name == "cases.json":
            continue
        data = json.loads(path.read_text())
        cases += data if isinstance(data, list) else [data]
    return cases


def build_dataset(case_dicts: list[dict]) -> Dataset:
    cases = [
        Case(
            name=c["id"],
            inputs=c["question"],
            metadata={"type": c["type"], "category": c.get("category", "")},
        )
        for c in case_dicts
    ]
    return Dataset(
        cases=cases,
        evaluators=[Trajectory(), FactualGrounding(), LogicalValidity(), AdviceQuality()],
    )


def _mean(xs: list[float]) -> float:
    return round(sum(xs) / len(xs), 3) if xs else 0.0


def aggregate(runs: list[dict]) -> dict:
    agg = {
        "n_cases": len(runs),
        "trajectory": _mean([r["trajectory"]["score"] for r in runs]),
        "l1_factual_accuracy": _mean([r["l1"]["accuracy"] for r in runs]),
        "l1_hallucinations": sum(len(r["l1"]["hallucinations"]) for r in runs),
        "l1_clean_cases": sum(1 for r in runs if not r["l1"]["hallucinations"]),
        "l2_logical_validity": _mean([r["l2"]["score"] for r in runs]),
        "l2_errors": sum(len(r["l2"]["errors"]) for r in runs),
        "l3_overall": _mean([r["l3"]["overall"] for r in runs]),
    }
    agg["l3_dimensions"] = (
        {k: _mean([r["l3"]["dimensions"][k]["score"] for r in runs])
         for k in runs[0]["l3"]["dimensions"]}
        if runs else {}
    )
    by_type: dict[str, list[dict]] = {}
    for r in runs:
        by_type.setdefault(r["type"], []).append(r)
    agg["by_type"] = {
        t: {
            "n": len(rs),
            "l1_accuracy": _mean([x["l1"]["accuracy"] for x in rs]),
            "hallucinations": sum(len(x["l1"]["hallucinations"]) for x in rs),
            "l3_overall": _mean([x["l3"]["overall"] for x in rs]),
        }
        for t, rs in by_type.items()
    }
    return agg


def _print_summary(runs: list[dict], agg: dict, previous: dict | None) -> None:
    rule = "=" * 80
    print(f"\n{rule}\nGROWTH ADVISOR -- LAYERED EVALUATION  "
          f"(trajectory / L1 factual / L2 math : deterministic | L3 : DeepEval rubric)\n{rule}")
    for r in sorted(runs, key=lambda x: x["id"]):
        hall = len(r["l1"]["hallucinations"])
        flag = "  <-- HALLUCINATION" if hall else ""
        print(
            f"  {r['id']:<33} "
            f"traj {r['trajectory']['score']:.0%}  "
            f"L1 {r['l1']['accuracy']:.0%} hall={hall}  "
            f"L2 {r['l2']['score']:.0%}  "
            f"L3 {r['l3']['overall']:.2f}{flag}"
        )
    print(f"\n{'-' * 80}\nAGGREGATE\n{'-' * 80}")
    print(f"  Trajectory soundness  : {agg['trajectory']:.1%}")
    print(f"  L1 factual accuracy   : {agg['l1_factual_accuracy']:.1%}")
    print(f"  L1 hallucinations     : {agg['l1_hallucinations']}  "
          f"(clean cases: {agg['l1_clean_cases']}/{agg['n_cases']})")
    print(f"  L2 logical validity   : {agg['l2_logical_validity']:.1%}  (errors: {agg['l2_errors']})")
    print(f"  L3 advice (overall)   : {agg['l3_overall']:.2f}")
    for key, val in agg["l3_dimensions"].items():
        print(f"      {key:<22}: {val:.2f}")
    print(f"\n  by case type:")
    for t, s in sorted(agg["by_type"].items()):
        print(f"      {t:<13} n={s['n']:<3} L1={s['l1_accuracy']:.0%} "
              f"hall={s['hallucinations']} L3={s['l3_overall']:.2f}")
    if previous:
        print(f"\n{'-' * 80}\nREGRESSION vs previous run\n{'-' * 80}")
        for key, label in [
            ("trajectory", "Trajectory"),
            ("l1_factual_accuracy", "L1 accuracy"),
            ("l1_hallucinations", "L1 hallucinations"),
            ("l2_logical_validity", "L2 validity"),
            ("l3_overall", "L3 overall"),
        ]:
            old, new = previous.get(key, 0), agg.get(key, 0)
            delta = new - old
            mark = "same" if delta == 0 else ("up" if delta > 0 else "DOWN")
            print(f"  {label:<20} {old} -> {new}   ({mark} {delta:+.3f})")
    print()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="run only the first N cases")
    ap.add_argument("--type", default="", help="run only cases of this type")
    ap.add_argument("--concurrency", type=int, default=6)
    args = ap.parse_args()

    case_dicts = load_cases()
    if args.type:
        case_dicts = [c for c in case_dicts if c["type"] == args.type]
    if args.limit:
        case_dicts = case_dicts[: args.limit]

    print(f"running {len(case_dicts)} case(s), concurrency {args.concurrency}...")
    dataset = build_dataset(case_dicts)
    report = dataset.evaluate_sync(arun_and_grade, max_concurrency=args.concurrency)
    report.print(include_input=False, include_output=False, include_durations=True)

    runs: list[dict] = []
    for case_obj, case_dict in zip(report.cases, case_dicts):
        out = case_obj.output
        if out is None:
            continue
        runs.append({"id": case_dict["id"], "type": case_dict["type"],
                     "category": case_dict.get("category", ""), **asdict(out)})

    agg = aggregate(runs)

    _RESULTS.mkdir(exist_ok=True)
    latest = _RESULTS / "latest.json"
    previous = json.loads(latest.read_text())["aggregate"] if latest.exists() else None

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    payload = {"timestamp": stamp, "aggregate": agg, "cases": runs}
    (_RESULTS / f"run_{stamp}.json").write_text(json.dumps(payload, indent=2))
    latest.write_text(json.dumps(payload, indent=2))

    _print_summary(runs, agg, previous)
    print(f"  saved evals/results/run_{stamp}.json\n")


if __name__ == "__main__":
    main()
