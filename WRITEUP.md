# Writeup — what the harness caught, and what's still weak

This is an honest log rather than a sales pitch. The interesting part of
building an evaluated agent turned out to be the iteration: most "failures" the
harness flagged were the *harness's own* bugs, a few were real agent problems,
and telling those apart is most of the work. I've tried to keep the facts hard
and the conclusions tentative — I'm fairly sure about what happened, less sure
my fixes are the best ones.

## 1. The first real lesson: a flat "accuracy %" is wrong

The initial proof-of-concept graded factual accuracy by checking whether every
number in an answer appeared in the tool results. It reported **80%** on a good
answer — which looked like a 20% hallucination rate.

It wasn't. Inspecting the 8 "ungrounded" numbers, **none were hallucinations**.
They were honest `÷12` arithmetic the agent had labelled, rounded references
("above $70"), and hypothetical prices the agent was *recommending*. A single
"accuracy" number conflated four things that need four different checks.

That is why the harness now classifies every number first (factual / derived /
comparative / recommendation) and routes each to the right layer. I think this
is the most important design point in the project: un-cheatable factual grading
is only possible *after* you know what kind of statement each number is.

## 2. The harness cried wolf — twice

Before trusting any flagged "hallucination", I checked it. Good thing:

- The L1 resolver matched the subject *"meditation apps"* to the SOSA segment
  *"AI apps"* (the substring `apps`), then graded a real price against the
  wrong data and called it a hallucination.
- L1 only looked at benchmark `value` fields, so real numbers living in segment
  labels (`"17-32 days"`) and notes (`"84% by Day 1"`) were flagged as invented.

Both were fixed (stricter resolution; extract numbers from the whole record).
The lesson I'd carry forward: an eval harness needs as much scrutiny as the
thing it evaluates, and a false positive is more dangerous than a false
negative because it quietly destroys trust in the number.

## 3. A real catch

In one run the agent claimed Insight Timer has **"26 million+ users"** — a
figure that is not in its data snapshot and that it never retrieved. L1 flagged
it correctly: the agent had stated a fact it could not support.

Honest caveat: the current L1 is a pure existence check, and `26` happens to be
close to `26.2%` elsewhere in the snapshot — so today that specific number
would slip through. This is the deliberate tradeoff of existence-checking (no
false positives, occasional false negatives on coincidental collisions). A
subject-scoped check with attribute resolution would catch it; it's listed in
"what I'd do next".

## 4. The L3 judge needed to be told what it was judging

The DeepEval judge initially scored calibration **0.30** on ordinary pricing
questions. Reading its reasoning, the cause was clear: the judge assumed a
context-free LLM and concluded the agent had *invented* all its pricing data —
so it penalised every correctly-retrieved figure.

Fixing this meant telling the judge, in its instructions, that the agent has
real tools, that a separate deterministic layer already verified the facts, and
what the *scope* of its data is (declining to quote Spotify is correct, not
evasion). Calibration jumped to ~0.85. The general lesson: an LLM judge is only
as good as its framing, and "judge advice, not facts" has to be made explicit
or the judge quietly does L1's job badly.

## 5. Good answer vs. bad answer

A **high-quality** answer (L3 ≈ 0.90) to *"how should I price my meditation
app?"*: it researches all five competitors, notes annual prices cluster at
\$59.99 and \$69.99–\$79.99, cites the SOSA churn benchmark, and commits —
"\$59.99/year, \$9.99/month, 14-day trial" — with the reasoning shown.

A **low-quality** answer (L3 ≈ 0.20) to the same question would stay grounded
in real data but never commit: "there's a range, many factors matter, weigh
them carefully." Same facts, no decision. The agent is hired to decide, so the
harness scores that as a near-fail — which I think is correct.

## 6. Where the agent is still weak

- **`trial_match_free_year`** — asked *"a competitor offers a full free year,
  should I match that?"*, the agent replies only with "what category is your
  app?" instead of researching the free-year players (Balance does exactly
  this) and presenting the tradeoff first. Two system-prompt revisions fixed
  the same over-deferral on other cases but not this one. My best guess is this
  is partly a Haiku ceiling — a stronger model would likely connect it — but I
  haven't proven that, and I'd rather leave it visible than over-tune the
  prompt to one case.

## 7. How the harness evolved — and where it's still soft

Two layers were added after the first pass. A **Trajectory** layer — deterministic
checks on the *path* the agent took (no redundant calls, no malformed calls, no
runaway loop), because evaluating only the final answer misses agent-specific
failure modes. And L3 moved from a holistic LLM score to an **adversarial rubric
checklist**: a skeptical reviewer answers a fixed set of yes/no questions per
dimension, so the verdict is a transparent checklist rather than a praise-poem.

That last change had its own lesson. The first adversarial prompt said "default
to fail" — and the judge failed *everything*, including genuinely good answers
(scores collapsed to a flat 0.40). Adversarial has to mean *critical and fair*,
not *punitive*. The fixed prompt discriminates: ~0.87 for a strong answer, ~0.07
for a platitude.

Still soft:

- **L3 variance.** An LLM judge wobbles run to run. The calibration harness puts
  a number on it: mean abs error ≈ 0.13 vs hand-rated gold. L3 is a *signal*;
  Trajectory/L1/L2 are the verdicts.
- **L2 isn't 100%.** The flags are claim-extraction noise — a rhetorical
  "a decade" parsed as a number, a benchmark misclassified as a derivation —
  not real arithmetic errors. The noise floor of an LLM-fed eval; shown, not
  special-cased away.
- **The calibration set is small** (8 examples, hand-rated by me). Real
  calibration needs several independent human raters; this is a stand-in.

## 8. What I'd do next

- Subject-scoped L1 with attribute resolution, to catch misattribution (a real
  number on the wrong app) without the false positives that approach caused
  earlier.
- Sample the L3 judge 3–5× per case and report the spread, so variance is a
  measured quantity rather than a caveat.
- A stronger agent model, and a wider golden set (more categories, more
  adversarial cases).
- Streaming in the web UI; right now a turn is a single request/response.
