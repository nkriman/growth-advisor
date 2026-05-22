# Growth Advisor — Spec

> Working name: **Growth Advisor**. A job-application demo for RevenueCat
> (Senior Product Engineer, Agents). The repo will be public on GitHub and
> deployed to a live URL.

---

> **Implementation note (as-built).** This file is the original plan. During
> the build the harness was moved onto industry frameworks rather than
> hand-rolled: **Pydantic AI** for the agent and claim extraction,
> **pydantic_evals** for the suite, **DeepEval** (`GEval`) for the L3 judge.
> L1/L2 stayed bespoke and deterministic — there is no off-the-shelf
> "un-cheatable factual grounding" metric. The model is Claude **Haiku 4.5**
> throughout (cheapest), and the `eval/` package is `evals/`. For the
> as-built system and current results, read `README.md` and `WRITEUP.md`.

## 1. Context — why this exists

RevenueCat is hiring engineers to build agentic features. Their AI agent,
**Rico**, is in public beta — positioned as an *"App Growth Advisor"* that turns
subscription data into decisions. The job posting names the hard part directly:
*"Own the reliability and quality of agent responses — prompt engineering,
context management, **evaluation**. You can look at an agent conversation and
tell whether it was good or bad and why."*

A demo that just rebuilds a chat-over-data agent proves nothing — RevenueCat
already has Rico. The demo has to be **additive**, and it has to engage the
problem they explicitly flagged: **how do you know an advisory agent is any
good, and can you prove it?**

The reviewers are deeply technical — CEO Jacob Eiting (career engineer) and
Head of Product Jens-Fabian Goetzmann (analytical, turned PMs into code-writing
"Product Engineers"). They will read the code and judge the *system*. Substance
over polish.

## 2. What we're building

An **advisory agent** that researches mobile-app subscription monetization, plus
a **layered evaluation harness** that measures its quality. Delivered as a live
web app with a dual-screen UI: the agent conversation on the left, the
evaluation running live on the right.

The agent operates **only on real, public data** — App Store / Google Play
listings, RevenueCat's published *State of Subscription Apps* (SOSA) report,
RevenueCat docs. No private/internal customer metrics. This is deliberate: see
§3.

**Live demo scenario (briefed):** the reviewer is handed a role —
*"You're building a meditation app. Ask the advisor how to monetize it."* — and
chats with the agent. A briefed scenario kills the blank-chat-box problem.

## 3. The evaluation philosophy (the core IP)

The honest constraint: **advice cannot be made 100% un-cheatable.** There is no
objective answer key for "should you test a 7-day trial." Claiming an
un-cheatable advice score would itself be the cheat. The senior move is a
**layered instrument, precise about what each layer proves**:

| Layer | Grades | Cheat-resistance | How |
|---|---|---|---|
| **L1 — Factual grounding** | Every premise the advice rests on | **Un-cheatable** — external real-world fact | Extract each factual claim, re-verify against the real source (App Store page / SOSA table). Headline metric: factual accuracy / hallucination count. |
| **L2 — Logical validity** | Does the conclusion follow from the premises? | **Un-cheatable by math** | Deterministic checks: arithmetic, percentage math, like-for-like metric comparison (e.g. annualizing churn), no numbers invented mid-reasoning. |
| **L3 — Advice quality** | Is it the *right call*? | **Honestly soft** | LLM-as-judge with a *published* rubric (`eval/rubric.md`), calibrated against human ratings on a sample — report judge↔human agreement so the reader knows how much to trust it. |

**Retrodiction sub-test** (`eval/retrodiction.py`): give the agent only SOSA
2024 data, ask for strategy, grade the advice against what SOSA 2026 *actually
showed happened*. The answer key is RevenueCat's own later publication — the
candidate cannot fabricate it. The one genuinely un-cheatable advice eval. Caveat
(state it openly): only works for macro-trend advice, and the base model may
already know some trends — so it is one sharp sub-test, not the whole harness.

**Auditability** closes the loop: the data snapshot is committed with full
provenance (raw HTML/JSON, source URLs, fetch timestamps) so anyone can
re-derive it from Apple/Google/RevenueCat and confirm it was not tampered with.

## 4. Architecture & tech

- **Language:** Python 3.11+
- **Agent:** Anthropic SDK, `claude-sonnet-4-6`, tool use + streaming, prompt caching
- **Judge (L3):** `claude-opus-4-7` — judgment quality matters more than speed offline
- **Web:** FastAPI + SSE streaming; single plain HTML page + vanilla JS (no framework)
- **Data:** pydantic models, pandas for SOSA tables
- **Deploy:** Modal (`.modal.toml` already present); Anthropic key as a Modal secret
- **Access control:** shared-password gate on the public URL (protect the API key)

## 5. Components

### 5.1 Agent (`agent/`)
- `advisor.py` — the agentic loop: multi-step tool calls, streaming, context management
- `prompts.py` — system prompt positioning it as a subscription growth advisor
- `tools.py` — tool definitions + implementations:
  - `search_apps(category, query)` — find competitor apps in a category
  - `get_app_listing(app_id, store)` — full listing: subscription products, prices, trial offers, ratings, ranking
  - `get_sosa_benchmark(category, metric)` — real SOSA benchmark numbers
  - `search_docs(query)` — RevenueCat docs / SDK references
  - `record_recommendation(summary, premises, action)` — structured capture of the final advice, so the eval can grade {premises, reasoning, action} cleanly

### 5.2 Data (`data/`)
- `snapshot/` — real public data, frozen + dated: `app_store/`, `play_store/`, `sosa/`
- `provenance/` — raw HTML/JSON, source URLs, fetch timestamps (auditable)
- Coverage: ~15–25 real apps across 2–3 categories (Health & Fitness incl.
  meditation must be rich — Calm, Headspace, Balance, Insight Timer, …; plus
  Language Learning and one more). SOSA 2026 + SOSA 2024 (for retrodiction).
- Built **once** by `scripts/build_snapshot.py` — not a live scraper.

### 5.3 Eval harness (`eval/`) — the centerpiece
- `factual.py` — L1: claim extraction + verification vs snapshot/source
- `logical.py` — L2: deterministic arithmetic / consistency checks
- `judge.py` — L3: LLM-judge against `rubric.md`
- `calibrate.py` — L3 calibration: judge scores vs human ratings → agreement metric
- `retrodiction.py` — the SOSA-2024→2026 un-cheatable advice sub-test
- `suite.py` — golden-suite runner: runs agent over all cases, scores L1/L2/L3,
  aggregates, diffs against the previous run (regression detection)
- `rubric.md` — the published L3 rubric
- `cases/` — 30–50 golden cases (JSON): scenario question + relevant facts + per-layer expectations
- **Promote-to-test-case**: capture a live turn → write a new `cases/*.json`

### 5.4 Web app (`app/`)
- `server.py` — FastAPI; SSE endpoints for agent stream + eval stream; password gate
- `static/index.html` — dual-screen UI:
  - **Left:** briefed-scenario intro, then the chat
  - **Right:** per-turn live eval — L1 claims ✓/✗, L2 checks, L3 rubric score
  - **Evals tab:** offline golden-suite results — aggregate L1/L2/L3, regression diff, retrodiction result
  - **Promote to test case** button

### 5.5 Deploy (`modal_app.py`)
- Modal app wrapping the FastAPI server; Anthropic key as secret; returns a live URL

## 6. File structure

```
growth-advisor/
├── README.md              # the pitch, how to run, the eval philosophy
├── WRITEUP.md             # good-vs-bad transcript critique (see §9)
├── SPEC.md                # this file
├── pyproject.toml
├── modal_app.py           # Modal deployment entrypoint
├── agent/
│   ├── advisor.py · prompts.py · tools.py
├── data/
│   ├── snapshot/{app_store,play_store,sosa}/
│   └── provenance/        # raw sources + timestamps
├── eval/
│   ├── factual.py · logical.py · judge.py · calibrate.py
│   ├── retrodiction.py · suite.py · rubric.md
│   └── cases/*.json
├── app/
│   ├── server.py
│   └── static/index.html
├── scripts/
│   └── build_snapshot.py  # one-time scraper
└── tests/
```

## 7. Live demo flow

1. Reviewer opens the URL → password gate → briefed-scenario screen.
2. **Left:** reviewer chats; the agent investigates (real competitor data + SOSA),
   then advises via `record_recommendation`.
3. **Right:** as each turn completes, the harness runs L1/L2/L3 live and shows
   per-claim verification, logical checks, and the rubric score.
4. Reviewer can hit **Promote to test case** → the turn becomes a golden case.
5. **Evals tab:** the offline suite — aggregate scores, regression diff vs last
   run, the retrodiction result.

## 8. Build phases

1. **Data snapshot** — scrape real public data once, commit with provenance.
2. **Agent + tools** — advisor working from a CLI/script.
3. **Eval harness** — L1, L2, L3, calibration, retrodiction, golden suite.
4. **Web app** — dual-screen UI + SSE + promote-to-test-case.
5. **Deploy** — Modal + password gate → live URL.
6. **Docs** — `README.md` + `WRITEUP.md`.

## 9. Deliverables beyond code

- **`README.md`** — leads with the eval philosophy (§3); this is what Jefago reads first.
- **`WRITEUP.md`** — a good-vs-bad agent transcript, why one is better, and the
  prompt/tool change that fixed it. This is the job description quoted back at them.
- **Honest failure reporting** — the suite reports where the agent *fails*
  (e.g. "44/50 factually clean; here are the 6 and why"). Reporting failures is
  the senior signal; a perfect score is a red flag.

## 10. Verification

- `python -m agent.advisor "<scenario>"` — agent runs, tools fire, output streams.
- `python -m eval.suite` — golden suite runs, per-layer aggregates + regression diff produced.
- `python -m eval.calibrate` — judge↔human agreement reported.
- Run `app/server.py` locally — walk the briefed scenario, confirm both panels update live.
- `modal deploy modal_app.py` — live URL works behind the password gate.
- Provenance check — `data/provenance/` lets the snapshot be re-derived from source.

## 11. Open decisions (resolve during build)

- **Agent name** — not "Rico" (their product). Pick a working name; frame the
  demo as *"a prototype exploring how Rico could be evaluated."*
- **Snapshot vs live-fetch** — default to dated snapshot (no scraper fragility
  mid-demo); optional live-fetch mode for the eval if time allows.
- **Category coverage** — meditation is mandatory (the briefed scenario);
  confirm the other 1–2 categories when building the snapshot.
- **Repo** — initialize `growth-advisor/` as its own git repository for the
  public GitHub submission.
