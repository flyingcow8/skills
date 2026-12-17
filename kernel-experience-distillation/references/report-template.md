# Kernel Session Review

## Mode and coverage
- Mode: current-session, session-file, or multi-session. Report the cutoff for visible current-session context; never claim that compacted or unavailable turns were reviewed.
- Source manifest: C for current conversation, S1/S2/... for selected files or transcripts. Record alias, supplied source label, line/turn range, parsed/total records if available, malformed/unsupported records, duplicate/overlap notices and gaps. Omit sensitive paths/identifiers. For current-session, use observable turn/tool anchors and mark report-local IDs.
- Workload, device/runtime, benchmark method, correctness tolerance; identify unknowns and incomparable runs.

## Attempts
Repeat the table separately for each source in multi-session. Use source-qualified references (S1:L17, C:turn-anchor); IDs must remain unique.

| ID | Case / hypothesis | Change | Build / correctness | Baseline → result (metric/unit) | Speedup / outcome | Evidence |
|---|---|---|---|---|---|---|

Do not use a numerical speedup if the pair is incomparable. Use the appropriate outcome (success, regression, correctness failure, build failure, inconclusive, not run); explain confounders.

## Experience candidates
Repeat for distinct lessons, positive and negative:

```yaml
id: descriptive-unique-id
title: concise-conditional-lesson
category: optimization # or failure, workflow, debugging
applicability:
  operator: unknown
  hardware: unknown
  shapes: []
  constraints: []
trigger: observed condition that motivates the decision
action: proposed concrete transformation
mechanism: plausible reason, and whether supported by evidence
evidence:
  - source: C or S1
    location: source-qualified line range, turn or call anchor
    correctness: unknown
    metrics: []
    comparison_limits: []
tradeoffs: []
counterexamples: []
validation_steps: []
rollback_condition: condition under which to reject or undo
confidence: hypothesis-only # observed-once, replicated, contradicted
status: needs-verification # candidate or do-not-use-under-tested-conditions
```

Use actual evidence, not placeholders presented as findings. Omit irrelevant optional fields or mark unknown. Preserve measured values and units. One report can refer to several source sessions by label.

## Cross-source synthesis (multi-session only)
| Candidate | Supporting independent evidence | Counterexamples / conflicts | Comparable conditions and limits | Confidence / validation needed |
|---|---|---|---|---|

Identify repeated copies/forks/retellings and exclude them from independent experiment counts. Explicitly qualify conflicting cases, incompatible metrics or uncertain provenance. Keep distinct hardware and shape scopes.

## Proposed skill changes
- Skill name and intent.
- Relevant triggers, conditional steps, correctness/performance gates, stop/rollback checks and pointer to evidence IDs.
- New SKILL.md draft or focused patch when requested; no raw trace dumps or confidential details.

## Follow-up validation
- Remaining uncertainties and the smallest experiments needed to resolve them.
- Indicate whether any files or skills were changed, and what remains to be reviewed.
