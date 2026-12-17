#!/usr/bin/env python3
"""Validate, write or verify a kernel experience review. Reads distilled JSON, not raw logs."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import secrets
import shutil
import sys

sys.dont_write_bytecode = True
from output_protocol import normalize, require
from render_review import eligible_lessons, render_candidate, render_report


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def loads(raw):
    result = json.loads(raw, object_pairs_hook=strict_object)
    require(isinstance(result, dict), "expected a single JSON review object")
    return result


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n"


def check_id(value):
    require(isinstance(value, str) and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,95}", value),
            "run ID must use letters, digits, hyphens or underscores and start with a letter or digit")


def artifacts(data):
    header = {k: data[k] for k in ("schema_version", "run_id", "mode")}
    # JSON flow style is a YAML 1.2 subset readable by JSON-only consumers too.
    return {
        "experiments.json": encode({**header, **{k: data[k] for k in
            ("language", "summary", "sources", "experiments", "synthesis", "follow_up")}}),
        "experiences.yaml": encode({**header, "experiences": data["experiences"]}),
        "candidate-skill/SKILL.md": render_candidate(data),
        "report.md": render_report(data),
    }


def read_file(path):
    require(not path.is_symlink() and path.is_file(), f"expected regular file {path.name}")
    return path.read_bytes().decode("utf-8")


def verify(directory):
    require(directory.is_dir() and not directory.is_symlink(), "expected a review directory")
    require(not (directory / "candidate-skill").is_symlink(), "unexpected symlink in review")
    review = loads(read_file(directory / "experiments.json"))
    lessons = loads(read_file(directory / "experiences.yaml"))
    for key in ("schema_version", "run_id", "mode"):
        require(key in review and review[key] == lessons.get(key), f"mismatched {key}")
    run_id = review.pop("run_id")
    check_id(run_id)
    require(isinstance(review.get("experiments"), list), "missing experiment list")
    for row in review["experiments"]:
        require(isinstance(row, dict), "invalid experiment")
        row.pop("speedup", None)
        row.pop("outcome", None)
    review["experiences"] = lessons.get("experiences")
    data = dict(normalize(review), run_id=run_id)
    for name, expected in artifacts(data).items():
        require(read_file(directory / name) == expected, f"generated view mismatch in {name}")
    return data


def save(data, root):
    # Never accept output paths from the untrusted transcript or review JSON.
    root = root.expanduser()
    require(not root.is_symlink(), "choose an output root that is not a symlink")
    root = root.resolve()
    skill = Path(__file__).resolve().parents[1]
    require(skill != root and skill not in root.parents, "choose a directory outside this skill")
    parts = root.parts
    require(not any(parts[i] in (".agents", ".codex", ".claude") and parts[i+1] == "skills"
                    for i in range(len(parts)-1)), "choose a directory outside installed skill paths")
    require(root != Path("/etc/codex/skills") and Path("/etc/codex/skills") not in root.parents,
            "choose a directory outside installed skill paths")
    views = artifacts(data)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = root / data["run_id"]
    target.mkdir(mode=0o700, exist_ok=False)
    try:
        (target / "candidate-skill").mkdir(mode=0o700)
        for name, text in views.items():
            with (target / name).open("xb") as stream:
                stream.write(text.encode("utf-8"))
        verify(target)
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", help="Review JSON path, or - for stdin")
    parser.add_argument("--output-dir", type=Path, help="Parent for a new run, default ./distillation")
    parser.add_argument("--run-id", help="Optional unique name for this run")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--verify", type=Path, metavar="RUN_DIR", help="Read back all four generated files")
    action.add_argument("--check-only", action="store_true", help="Validate input and render in memory only")
    args = parser.parse_args()
    if args.verify is not None and (args.input or args.output_dir or args.run_id):
        parser.error("--verify takes only the review directory")
    if args.check_only and args.output_dir:
        parser.error("--check-only does not write files")
    if args.verify is None and not args.input:
        parser.error("supply a JSON path or - for stdin")
    directory = None
    try:
        if args.verify is not None:
            directory = args.verify
            data = verify(directory)
            status = "verified"
        else:
            raw = sys.stdin.buffer.read() if args.input == "-" else Path(args.input).read_bytes()
            payload = loads(raw.decode("utf-8"))
            run_id = args.run_id
            if run_id is None:
                run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + secrets.token_hex(4)
            check_id(run_id)
            data = dict(normalize(payload), run_id=run_id)
            if args.check_only:
                for text in artifacts(data).values():
                    text.encode("utf-8")
                status = "checked"
            else:
                directory = save(data, args.output_dir or Path("distillation"))
                status = "written-and-verified"
        print(json.dumps(dict(status=status, schema_version=data["schema_version"],
                              run_id=data["run_id"], mode=data["mode"],
                              directory=str(directory) if directory else None,
                              experiments=len(data["experiments"]), experiences=len(data["experiences"]),
                              draft_rules=len(eligible_lessons(data)))))
    except (OSError, ValueError, OverflowError, RuntimeError) as exc:
        print(f"Review error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
