# GPU kernel experiment evidence rules

## Reconstruct and compare

- Define the unit of analysis as an optimization attempt (hypothesis → code/config change → build → correctness → benchmark/profiling → decision). An attempt may span many tool events; a single tool result may include multiple shapes. Distinguish unsuccessful builds, numerical failures, performance regressions, inconclusive tests and successful runs.
- Link each claim to source-qualified locations (for example S1:L17, S2:L21–24), plus call IDs if needed. In current-session, use report-local visible turn/tool anchors instead of inventing original log line numbers. A command invocation is not proof of successful execution. An assistant's explanation of a result is not the measurement itself.
- For latency, compare baseline/optimized and compute speedup = baseline / optimized; latency reduction = (baseline - optimized) / baseline × 100%. For throughput, compute speedup = optimized/baseline. Never divide incompatible metrics; normalize time units first. Keep measured values, units and shape labels visible.
- Match device/architecture, operator and implementation, input shape and layout, dtype, correctness tolerance, measurement method (warmup, repetitions, statistic, stream, CUDA Graph mode), and other relevant runtime settings. Record unknowns; don't call partially specified setups identical. Do not compare different workloads or baseline revisions as though only a single code optimization changed.
- If multiple code changes were bundled together, attribute improvement to the bundle, not an isolated technique without ablation. Distinguish independent tests from repeated logging of the same test.
- Only consider performance improvement a credible success when correctness passes on the compared case(s). Build success alone is not correctness. A faster incorrect kernel is a negative result. Report correctness details and untested cases separately.
- Use profiling counters as observed evidence; infer bottlenecks only with appropriate qualifications. Peak percentages require clear denominators. Changes in occupancy, bandwidth, register count, shared memory or instruction count don't by themselves prove causality.
- Track exact tested scope rather than turning one case into a universal default. For GPU optimization consider batch, sequence length, head dimension, dtype, strides/layout, group size, block/warp mapping, register pressure, shared-memory footprint, cache behavior, parallelism, synchronization and workspace overhead when relevant. Do not manufacture these values.
- Distinguish algorithm and implementation effects, compiler/runtime version, heuristic/dispatch behavior, autotuning and host overhead. Retain portability boundaries (e.g. device-specific execution width, instruction support, compiler behavior).
- Treat model text suggesting a future modification as a hypothesis, even if it sounds plausible.

## Promote cautiously

| Evidence | Candidate confidence |
|---|---|
| Hypothesis or prose-only result, incomplete run, missing benchmark | hypothesis-only |
| One completed comparable run with appropriate correctness evidence | observed-once |
| Multiple distinct comparable and correct tests across specified cases or reruns | replicated, with scope specified |
| Inconsistent effects or failed correctness under relevant tested conditions | contradicted, with scope specified |

Use candidate status even for a replicated lesson until its intended applicability and quality gates have been reviewed. Record negative lessons with conditions; avoid universal prohibitions based on a single failed setting.

For each proposed rule include a plausible mechanism (mark unverified mechanisms), testing steps, conditions for switching strategies and required validation. Prefer "try X if Y; measure Z; revert if W" over "always use X."

For conflicting cases (e.g. split-KV helps low batch and long KV, regresses short KV), keep separate observations and propose a conditional rule rather than averaging away the regression.

## Consolidate multiple sources

- Declare a source manifest and scope first. Use the original source alias and line/turn reference in every observation. Keep tool-call matching local to each source; identical call IDs in different files are not sufficient evidence of the same run.
- Build per-source attempts before clustering candidate lessons by transformation, bottleneck and applicability. Preserve each distinct baseline and test configuration.
- Check independence: exact file copies, shared prefixes from resume/fork, identical experiment outputs and retold results are not independent measurements. Flag ambiguous provenance and avoid counting them as additional confirmations. Duplicate files can still be retained in the audit trail.
- Compare normalized units only within compatible cases. Cross-session speedups are relative to their own baselines; do not compute a pooled ratio or mean across incomparable baselines, devices, workloads or benchmark methods.
- A replicated candidate requires evidence of distinct comparable correct experiments; absence of conflicting evidence is not replication. If distinct shapes show differing effects, retain each scope. If genuinely comparable repeats disagree, label contradicted or needs-verification and propose the smallest isolating test.
- Cross-device validation is distinct from cross-shape validation. Do not assume instruction semantics, execution width, compiler behavior, occupancy or memory costs transfer across architectures. Split portable workflow advice from device-specific performance claims.
- When combining a visible current conversation and historic logs, check whether the current conversation is a continuation or summary of those logs; avoid double counting.
