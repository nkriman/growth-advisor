# Growth Advisor

A prototype exploring one question: **how do you know an advisory AI agent is
any good — and can you prove it?**

It's a small advisory agent (think a focused slice of RevenueCat's *Rico*) that
researches mobile-app subscription monetization, paired with a layered
evaluation harness that grades every answer it gives. The harness is the point.
The agent is mostly there to have something real to evaluate.

This was built as a job-application demo. It is a prototype, not a product —
the limitations are real and written down (see [`WRITEUP.md`](WRITEUP.md)).

---

## The idea

Anyone can build a chat agent over some data. The hard part — the part the
RevenueCat "Agents" role is actually about — is *reliability and evaluation*:
being able to look at an agent's answer and say whether it was good, and why.

The trap is that "evaluating an advisory agent" sounds like one problem but is
really four, with very different honesty profiles. The harness has four layers
and is explicit about what each one can and cannot prove:

| Layer | Grades | How | Cheat-resistance |
|------|--------|-----|------------------|
| **Trajectory** | The path the agent took | Deterministic checks on the tool-use trace — no redundant calls, well-formed calls, no runaway loop | **Un-cheatable** — structural facts about the trace |
| **L1 — Factual grounding** | Every figure the agent stated | Deterministic check against the real, committed data snapshot (plus numbers from the user's own question) | **Un-cheatable** — a number is either in real data or it is not |
| **L2 — Logical validity** | Every figure the agent *derived* | Deterministic recomputation from the agent's own stated numbers | **Un-cheatable by math** — arithmetic is not an opinion |
| **L3 — Advice quality** | Is the recommendation actually good? | An adversarial rubric checklist — a skeptical LLM reviewer answers a fixed set of yes/no questions per dimension | **Honestly soft** — and *calibrated*, so you know how soft |

The honest move is the last column. There is no objective answer key for "is
this good advice", so L3 cannot be un-cheatable — and pretending otherwise
would itself be the cheat. Instead L3 is measured: `evals/calibrate.py` reports
how closely the judge tracks hand-rated examples, so a reader knows exactly how
much weight an individual L3 score can bear.

One genuinely un-cheatable test of *advice* does exist, and the harness uses it:
**retrodiction** (`evals/retrodiction.py`) restricts the agent to RevenueCat's
2024 *State of Subscription Apps* data, asks for forward-looking strategy, and
scores the advice against what the 2026 report actually reported. The answer
key is RevenueCat's own later publication.

## Current results

From the 23-case golden suite (`evals/results/latest.json`), on Claude
**Haiku 4.5** (cheapest model — one config knob in `agent/config.py`):

- **Trajectory:** 100% — every run took a sound tool-use path
- **L1 factual grounding:** 100% — 0 hallucinations, every case clean
- **L2 logical validity:** ~90% — the flags are claim-extraction noise, not real arithmetic errors (see `WRITEUP.md`)
- **L3 advice quality:** ~0.68 overall — the judge is *adversarial*, so this is a deliberately critical number, not a vanity score
- **L3 judge calibration:** mean abs error ≈ 0.13 vs hand-rated gold — i.e. trust an individual L3 score to roughly ±0.13
- **Retrodiction alignment:** 0.85

## Quickstart

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...

python -m evals.suite          # run the 23-case layered evaluation
python -m evals.calibrate      # measure how much to trust the L3 judge
python -m evals.retrodiction   # the un-cheatable advice test
python -m scripts.build_snapshot   # provenance report for the data

# the web app (dual-screen: chat on the left, live evaluation on the right)
GROWTH_ADVISOR_PASSWORD=... uvicorn app.server:app --reload
```

Deploy to a public URL with Modal: see [`modal_app.py`](modal_app.py).

## How it's built

- **Agent** — Pydantic AI agent, three tools over a real public-data snapshot
  (`agent/`); every run captures a trace (reasoning + tool calls + tokens).
- **Data** — real App Store / Play Store pricing for meditation and
  language-learning apps, plus real RevenueCat SOSA benchmarks. Committed with
  per-record source URLs (`data/snapshot/`); the agent never invents data and
  the snapshot is auditable. It includes a real unmonetized app — *Breathwork
  Minimal* — so the agent can be asked to advise on monetizing it.
- **Harness** — `pydantic_evals` Dataset/Cases/Evaluators orchestrates the run;
  Trajectory/L1/L2 are deterministic Python; L3 is an adversarial rubric-checklist
  judge; retrodiction uses DeepEval `GEval` (`evals/`).
- **Web app** — FastAPI + a single static page, dual-screen: chat + agent trace
  on the left, the live layered evaluation on the right (`app/`).

```
agent/      advisor (Pydantic AI), tools, prompt, model config
data/       committed real-data snapshot + provenance
evals/      claims · trajectory · factual (L1) · logical (L2) · judge (L3)
            harness · suite (pydantic_evals) · calibrate · retrodiction
            rubric.md · cases/ · results/
app/        FastAPI server + dual-screen UI
scripts/    snapshot provenance report
tests/      deterministic-layer tests (no API key needed)
```

## Honest limitations

This is a prototype and the rough edges are documented, not hidden — see
[`WRITEUP.md`](WRITEUP.md) for what the harness caught, where the agent is
still weak, and what I'd do next.
