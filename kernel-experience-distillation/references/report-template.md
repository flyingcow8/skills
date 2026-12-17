# Inline kernel optimization review

Use this outline for chat-only reviews. Match the output protocol's vocabulary and evidence gates. Omit file receipts. Keep the user's language.

## Main finding and coverage

Lead with the most useful scoped decision and its strongest limitation. Identify mode, protocol version, source aliases, reviewed range or current context cutoff, available counts, gaps, excluded duplicates and uncertainties. Describe relevant hardware, runtime, measurement method, workload and tolerance. Omit sensitive paths or identifiers.

## Experiments

List each source separately. Use report-local turn/tool anchors for current context and original source lines for JSONL.

| ID | Case | Hypothesis and change | Build / correctness | Baseline → result with unit | Speedup / outcome | Evidence and limits |
|---|---|---|---|---|---|---|

Show no speedup for invalid, incomparable or unverified results. Keep negative observations and failures visible.

## Experience candidates

For each lesson give its ID, category, title, scope, trigger, proposed action, mechanism and evidence limitations. Cite supporting and counterexample experiment IDs. Include trade-offs, validation steps, rollback condition, confidence, status and rationale. If the user requests structured text inline, use the protocol's experience records.

## Cross-session synthesis

Include only for multi-session. Identify independent observations, overlaps, conflicting outcomes and limits by hardware and workload. Do not average incompatible results or count repeated logs as separate confirmations.

## Follow-up

Propose the smallest experiments needed to resolve uncertainty. Include a scoped candidate draft inline when requested and supported by evidence. State explicitly when nothing qualifies for promotion.
