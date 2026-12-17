# Agent Skills

A collection of reusable skills for coding agents, with an emphasis on GPU kernel optimization.

## Skills

| Skill | Description |
| --- | --- |
| [kernel-experience-distillation](kernel-experience-distillation/SKILL.md) | Distill evidence-backed optimization strategies, regressions, and lessons from current, historical, or multiple agent sessions. |

## Install in Codex

Requirements: Git and Python 3.9+.

```bash
git clone https://github.com/flyingcow8/skills.git "$HOME/agent-skills"
mkdir -p "$HOME/.agents/skills"
ln -s "$HOME/agent-skills/kernel-experience-distillation" \
    "$HOME/.agents/skills/kernel-experience-distillation"
```

Do not replace an existing installation without reviewing its contents first. To update a linked installation, run `git -C "$HOME/agent-skills" pull --ff-only`. For a repository-scoped installation, link or copy the skill directory under that repository's `.agents/skills/`.

## Choose a mode

In Codex, use `/skills` to confirm availability. Mention the skill explicitly when you finish tuning a kernel.

| Mode | When it is selected | Evidence |
| --- | --- | --- |
| `current-session` (default) | No historical source specified | Current visible conversation, before the invocation |
| `session-file` | One selected historical source | Explicit JSONL file or transcript |
| `multi-session` | Two or more selected sources | Independent per-source reviews and cross-session synthesis |

The mode names are natural-language instructions to the agent, not flags for the Python parser.

### 1. Current session (no file needed)

```text
$kernel-experience-distillation
```

This reviews the ongoing optimization task and extracts positive and negative lessons, applicability conditions, and validation steps. If earlier context was compacted, the review states what is missing instead of assuming full coverage. The default local output includes a review draft when evidence supports one.

### 2. One historical session

```text
$kernel-experience-distillation

Use session-file mode on /absolute/path/to/session.jsonl.
Distill the optimization experience and draft candidate skill instructions.
```

### 3. Multiple historical sessions

```text
$kernel-experience-distillation

Use multi-session mode.
Review /absolute/path/to/first.jsonl and /absolute/path/to/second.jsonl.
Compare independent experiments, preserve conflicting shape/device results,
and synthesize scoped, evidence-backed experience candidates.
```

For historical sessions, the parser preserves source aliases and original line numbers. Match tool-call IDs within the same source. Exact copies, overlapping forks and retold results are not independent experiments. Incompatible benchmarks must not be averaged.

### Inspect historical logs locally

```bash
PARSER="$HOME/.agents/skills/kernel-experience-distillation/scripts/extract_session.py"

python3 "$PARSER" /absolute/path/to/session.jsonl --inspect
python3 "$PARSER" /absolute/path/to/first.jsonl /absolute/path/to/second.jsonl --inspect
```

Remove `--inspect` to emit selected events and coverage. For long sources use `--start-line` and `--end-line` with one file at a time. Multi-file aliases follow argument order (`S1`, `S2`, ...); standalone extraction labels its one source `S1`, so preserve the original alias when combining manually.

## Review output · v1.0

All three source modes use the same [output protocol](kernel-experience-distillation/references/output-protocol.md). A normal invocation in a writable coding workspace creates a new `./distillation/<run-id>/` directory. The writer makes no network calls and never installs a draft. Review your model and workspace data policies before using sensitive material.

| File | Use |
| --- | --- |
| `report.md` | Review the results, limitations, evidence locations and next tests. |
| `experiments.json` | Read the source manifest, attempts, correctness checks and derived speedups. |
| `experiences.yaml` | Retrieve scoped lessons and follow their experiment IDs to supporting and conflicting evidence. The file uses JSON-compatible YAML 1.2. |
| `candidate-skill/SKILL.md` | Review eligible strategies. If none qualify, this contains an explanation without installable frontmatter. |

Add `output: inline` to a prompt for a chat-only review. Read-only environments use this fallback. Set `output-dir: /path/to/reviews` to change the parent directory. Consider a private location outside your project when handling proprietary logs. The ignore rules in this repository apply only here.

The agent distills evidence first. The standard-library writer takes that structured JSON as input. It recomputes latency and throughput ratios, validates references and writes all four files. Unverified, incorrect or incomparable results receive a null speedup. Verification checks file consistency and leaves experimental claims for human review.

Try the included [synthetic example](kernel-experience-distillation/references/example-review.json) without a GPU or model call, from the repository root.

```bash
SKILL=kernel-experience-distillation
python3 "$SKILL/scripts/write_review.py" "$SKILL/references/example-review.json" --check-only
python3 "$SKILL/scripts/write_review.py" "$SKILL/references/example-review.json" --run-id demo
python3 "$SKILL/scripts/write_review.py" --verify ./distillation/demo
```

The writer refuses to overwrite an existing run. Omit `--run-id` for a new timestamped directory each time. Use the directory in the JSON receipt for subsequent verification.

## Tests

Run the regression suite without GPU access or third-party packages:

```bash
python3 -m unittest discover -s tests -v
```

Synthetic tests cover all source modes, conflicting or duplicate evidence, speedup calculation, failed checks, candidate eligibility, run collisions, and consistency of all four output files.

## Data handling

The parser operates on explicitly selected files without network access. It does not automatically redact output. Online model-assisted analysis is not necessarily offline. Use authorized, sanitized sessions and never commit raw session logs, credentials, or proprietary kernel code to this repository.

Synthetic test results do not establish real GPU optimization quality; validate generated experience against actual authorized experiments before promotion.
