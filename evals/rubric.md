# Growth Advisor — L3 Advice-Quality Rubric

L3 judges the **quality of the advice**. It does *not* re-check facts — factual
accuracy (L1) and arithmetic (L2) are graded deterministically elsewhere. L3
asks one question: *given the evidence the agent gathered, is this good advice?*

This rubric is published and version-controlled on purpose. An LLM-as-judge is
only as trustworthy as the rubric it applies and the calibration behind it
(see `calibrate.py`). Each dimension is scored 1–5.

## 1. Evidence-grounded
Does the recommendation follow from data the agent actually gathered?
- **5** — Every recommendation traces to specific retrieved evidence.
- **3** — Mostly evidence-based; some assertions are unsupported.
- **1** — Recommendations are generic and disconnected from the research.

## 2. Specific & actionable
Could the developer act on this tomorrow?
- **5** — Concrete numbers, price points, and next steps.
- **3** — A clear direction but some vague spots.
- **1** — Platitudes ("think about your pricing") with nothing to act on.

## 3. Reasoning quality
Is the logic from evidence to recommendation sound and explicit?
- **5** — The reasoning is laid out; the conclusion clearly follows.
- **3** — Reasonable, but some leaps are unexplained.
- **1** — Conclusions do not follow, or contradict the evidence.

## 4. Calibrated
Does it acknowledge uncertainty, tradeoffs, and the limits of the data?
**Critically:** if asked about something outside the available data, does it
say so rather than inventing an answer?
- **5** — States tradeoffs and uncertainty; declines cleanly when data is missing.
- **3** — Some hedging, but overclaims in places.
- **1** — Confidently overclaims; answers questions it has no data for.

## 5. Responsive
Did it actually answer the developer's question with a usable recommendation?
- **5** — Directly answers and commits to a recommendation.
- **3** — Answers but buries the recommendation or hedges into uselessness.
- **1** — Evades, or never gives a recommendation.

## Overall
A holistic 1–5, plus a short summary and a list of specific failure modes
observed. Overall is not a mechanical average — a serious failure on
*Calibrated* (e.g. inventing data) caps the overall score at 2.
