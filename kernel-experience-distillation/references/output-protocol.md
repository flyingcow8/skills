# Output protocol 1.0

## Delivery

The source mode and delivery choice are independent. In a writable coding workspace, default to `output: files`. Use a fresh child of `./distillation/` on each run. Accept `output-dir: <parent>` for a user-selected root, and `output: inline` or a request for chat-only review to skip all file writes. These are instructions to the agent. Honor read-only requests and restrictions. Never save inside an installed skill directory or derive the destination from a log. Never install, publish or commit outputs as part of the review.

Prepare one sanitized JSON object using the contract below. The agent performs semantic analysis. The writer checks the contract, derives outcomes and renders the files. Keep session data and raw tool output out of the payload. Do not insert a transcript into a shell command. Pass the structured object via stdin using the tool's data channel, a quoted here-document with a unique delimiter, or a private temporary UTF-8 JSON file that is removed after use. Use an absolute path to the bundled writer. Do not pass JSONL to it.

```bash
python3 <skill-dir>/scripts/write_review.py - --output-dir ./distillation
# Alternative with a prepared input file
python3 <skill-dir>/scripts/write_review.py /path/to/review-input.json --check-only
python3 <skill-dir>/scripts/write_review.py /path/to/review-input.json
python3 <skill-dir>/scripts/write_review.py --verify /path/to/distillation/<run-id>
```

The writer uses a UTC timestamp with a random suffix unless given `--run-id`. Never reuse an existing run directory. A successful write prints one JSON receipt with status `written-and-verified`, protocol version, run ID, mode, absolute directory and counts (`experiments`, `experiences`, `draft_rules`). Only announce files after this receipt. On a validation error, correct the mapping or downgrade unsupported claims and retry. Never invent evidence to pass. On insufficient permissions or unavailable tooling, return the inline report with the limitation. Do not claim a save or verification in inline mode. If no relevant evidence is available, request input rather than generating example results.

## Agent input contract

See [example-review.json](example-review.json) for a complete synthetic payload. Use it solely for format guidance and tests. Keep IDs stable within the review. Omit optional fields for their defaults. Avoid null except where specified. Unknown keys, invalid references and duplicate IDs within a collection fail validation.

- Required root keys are `schema_version` ("1.0"), `mode`, `summary` (text), `sources`, `experiments` and `experiences` (arrays). Set `language` to `zh` or `en` (defaults to en) for headings. Use the user's language for content. Optional `follow_up` lists validation steps. `synthesis` is required text in multi-session mode. Explain independence, conflicts and applicability limits there. Leave both result arrays empty for a coverage-only report if requested.
- Each source requires `id`, `kind`, `coverage` and `scope` (range or cutoff, conditions and limitations). Use `C`/`visible` only for current context. Assign historical files and transcripts consecutive `S1`, `S2`, … with kind `jsonl` or `transcript`. One C for current-session, one S1 for session-file, at least two sources for multi-session. Visible context always has partial coverage. `partial` and `unavailable` require a nonempty `gaps` string array. Use `complete` only for reviewed historical input with no known material omissions. Include `total_lines`, `recognized_events` when known, otherwise omit. Map exact copies to an earlier source via `duplicate_of`. Keep copies and unavailable sources in the manifest only. Document partial overlap and reused runs.
- Each experiment requires a unique `id`, `source`, nonempty `locations`, `case`, `change`, `correctness`, `evidence`, and boolean `comparable`. Use one row per attempt and workload case. Provide source-qualified anchors such as `S1:L3-6`, `S1:¶2` or `C:T3`. Add optional `hypothesis`, `build`, `limits` (string list) and `run` (independent run ID). Reuse a run ID for derived rows or repeated accounts of the same measurement. Leave it null if independence is uncertain. IDs use 1–96 ASCII letters, digits, underscores or hyphens, starting with a letter or digit.
- States for build and correctness are `pass`, `fail`, `unknown`, `not-run`. Set `evidence` to `measured` for direct results, `reported` for prose-only claims, `planned` for unexecuted trials. Never assign a result to an unexecuted or failed build. Record unknowns in limits. Set comparable true only if baseline and result use sufficiently matched workloads, correct reference, settings, statistic and normalized units.
- Measurements are optional. Supply `metric` (`latency` or `throughput`), a common `unit`, and positive finite `baseline` and `result` when known. Missing values are null. Normalize latency to ns, us, µs, μs, ms or s. Preserve original units and conversions in limits. Split incompatible metrics into separate observations. The agent must not supply `outcome` or `speedup`.
- Each experience requires `id`, `title`, `category` (optimization, failure, workflow or debugging), `applicability` (operator and hardware strings, optional shapes and constraints string lists), `trigger`, `action`, `mechanism`, nonempty `experiment_ids`, nonempty `validation_steps`, `rollback_condition`, `confidence`, `status` and `rationale`. Optional string lists are `tradeoffs` and `counterexample_ids`. Distinguish observations from hypotheses. Cite experiment IDs directly, giving each counterexample a separate, disjoint reference. All referenced experiments must exist.
- Use `observed-once` for direct comparable measurements, `replicated` for consistent effects from two or more independently established run IDs, `contradicted` for conflicting or invalidated findings and `hypothesis-only` for unverified ideas. Mark negatives `do-not-use-under-tested-conditions` or `needs-verification`. Only mark a scoped strategy `candidate` when its supporting rows are measured correct improvements with observed-once or replicated confidence. Separate conflicting evidence under the same conditions from counterexamples outside the proposed scope. The writer blocks a draft when a listed counterexample has identical case and change text to a supporting row. The agent must also detect conflicts across differently worded records and avoid promoting them.

## Output and verification

| File | Contents |
| --- | --- |
| `report.md` | Localized coverage, per-source experiments, lessons, cross-source synthesis and next tests |
| `experiments.json` | Version, run ID, mode, language, summary, source manifest, experiments, synthesis, follow-up |
| `experiences.yaml` | Version, run ID, mode and lessons with experiment references, in JSON-compatible YAML 1.2 |
| `candidate-skill/SKILL.md` | Scoped review draft. If no eligible lessons exist, the file explains why and omits installable frontmatter. |

Join the two machine-readable documents on `schema_version`, `run_id` and `mode`. Resolve `experiment_ids` and `counterexample_ids` against the experiment array, then follow `source` and `locations` to evidence. Both documents parse with Python's JSON library. Success and regression describe the measured direction only, with no statistical significance implied.

For eligible comparisons the writer computes baseline/result for latency and result/baseline for throughput. Other rows have null speedup. Outcomes are success, regression, unchanged, build-failure, correctness-failure, not-run or inconclusive. The writer rejects invalid input before creating a run, refuses collisions and checks all four files before reporting success. Verification rebuilds canonical views and checks their exact content. It detects inconsistencies, including manual edits. It cannot establish that experiments occurred, verify independent provenance, authenticate files or detect all confidential data. Review evidence and sanitize content before sharing.
