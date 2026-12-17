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

This reviews the ongoing optimization task and extracts positive and negative lessons, applicability conditions, and validation steps. If earlier context was compacted, the review states what is missing instead of assuming full coverage. Add "draft a candidate SKILL.md" when you want a proposed reusable skill.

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

The skill is review-only by default. It does not overwrite or install generated skills unless explicitly authorized.

## Tests

Run the regression suite without GPU access or third-party packages:

```bash
python3 -m unittest discover -s tests -v
```

The tests use generated synthetic JSONL to check single-file compatibility, coverage, multi-source isolation, duplicate detection, incomplete sources and input validation.

## Data handling

The parser operates on explicitly selected files without network access. It does not automatically redact output. Online model-assisted analysis is not necessarily offline. Use authorized, sanitized sessions and never commit raw session logs, credentials, or proprietary kernel code to this repository.

Synthetic test results do not establish real GPU optimization quality; validate generated experience against actual authorized experiments before promotion.
