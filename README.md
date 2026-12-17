# Agent Skills

A collection of reusable skills for coding agents, with an emphasis on GPU kernel optimization.

## Skills

| Skill | Description |
| --- | --- |
| [kernel-experience-distillation](kernel-experience-distillation/SKILL.md) | Distill evidence-backed optimization strategies, regressions, and lessons from selected Codex sessions. |

## Install in Codex

Requirements: Git and Python 3.9+.

```bash
git clone https://github.com/flyingcow8/skills.git "$HOME/agent-skills"
mkdir -p "$HOME/.agents/skills"
ln -s "$HOME/agent-skills/kernel-experience-distillation" \
    "$HOME/.agents/skills/kernel-experience-distillation"
```

Do not replace an existing installation without reviewing its contents first. To update a linked installation, run `git -C "$HOME/agent-skills" pull --ff-only`. For a repository-scoped installation, link or copy the skill directory under that repository's `.agents/skills/`.

In Codex, use `/skills` to confirm availability, then explicitly invoke:

```text
$kernel-experience-distillation

Review the selected kernel optimization session at /absolute/path/to/session.jsonl.
Extract successful optimization strategies, unsuccessful attempts, applicability
conditions, supporting evidence, and candidate skill instructions.
Review only; do not overwrite or install another skill.
```

To inspect the selected log locally:

```bash
python3 "$HOME/.agents/skills/kernel-experience-distillation/scripts/extract_session.py" \
    /absolute/path/to/session.jsonl --inspect
```

## Data handling

The parser operates on an explicitly selected file without network access. It does not automatically redact output. Online model-assisted analysis is not necessarily offline. Use authorized, sanitized sessions and never commit raw session logs, credentials, or proprietary kernel code to this repository.

The initial skill has been tested using synthetic logs; real hardware/session validation remains outstanding.
