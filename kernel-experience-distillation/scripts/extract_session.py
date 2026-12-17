#!/usr/bin/env python3
"""Extract selected Codex JSONL events without searching history or executing content."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys


def message_text(content):
    if isinstance(content, str):
        return [content], 0
    if not isinstance(content, list):
        return [], 1
    texts, omitted = [], 0
    for part in content:
        if isinstance(part, str):
            texts.append(part)
        elif (isinstance(part, dict) and part.get("type") in
              {"text", "input_text", "output_text"} and isinstance(part.get("text"), str)):
            texts.append(part["text"])
        else:
            omitted += 1
    return texts, omitted


CALLS = {"function_call", "custom_tool_call", "tool_call"}
RESULTS = {"function_call_output", "custom_tool_call_output", "tool_call_output"}
EVENT_FALLBACKS = {
    "user_message": ("message",),
    "agent_message": ("message",),
    "exec_command_end": ("call_id", "command", "exit_code", "duration", "stdout",
                         "stderr", "aggregated_output", "formatted_output", "status"),
    "patch_apply_end": ("call_id", "stdout", "stderr", "changes", "success", "status"),
}


def select_fields(payload, keys):
    return {k: payload[k] for k in keys if k in payload}


def extract(entry):
    """Return (normalized event or None, classification), excluding hidden reasoning."""
    kind = entry.get("type")
    payload = entry.get("payload")
    if not isinstance(payload, dict):
        return None, "unsupported:" + str(kind)
    subtype = payload.get("type")
    if kind == "response_item":
        if subtype == "message":
            role = payload.get("role")
            if role not in {"user", "assistant"}:
                return None, "excluded:non-conversation-message"
            texts, omitted = message_text(payload.get("content"))
            if not texts:
                return None, "excluded:non-text-message"
            return {"kind": "message", "role": role, "text": texts,
                    "omitted_content_parts": omitted}, "message"
        if subtype in CALLS:
            return {"kind": "tool_call", "type": subtype,
                    **select_fields(payload, ("call_id", "name", "arguments", "input", "status"))}, "tool_call"
        if subtype in RESULTS:
            return {"kind": "tool_result", "type": subtype,
                    **select_fields(payload, ("call_id", "output", "status"))}, "tool_result"
        if subtype == "reasoning":
            return None, "excluded:reasoning"
        return None, "unsupported:response_item:" + str(subtype)
    if kind == "event_msg" and subtype in EVENT_FALLBACKS:
        return {"kind": "supplemental_event", "type": subtype,
                **select_fields(payload, EVENT_FALLBACKS[subtype])}, "supplemental_event:" + subtype
    if kind in {"session_meta", "turn_context"}:
        return None, "excluded:" + kind
    if kind == "event_msg" and subtype in {"token_count", "agent_reasoning"}:
        return None, "excluded:" + subtype
    return None, "unsupported:" + str(kind) + ":" + str(subtype)


def emit(obj):
    print(json.dumps(obj, ensure_ascii=True, separators=(",", ":")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path, help="Explicit user-selected Codex JSONL file")
    parser.add_argument("--inspect", action="store_true", help="Emit counts only; no transcript content")
    parser.add_argument("--start-line", type=int, default=1)
    parser.add_argument("--end-line", type=int)
    args = parser.parse_args()
    if args.start_line < 1 or (args.end_line is not None and args.end_line < args.start_line):
        parser.error("Require 1 <= start-line <= end-line (when provided)")
    if not args.session.is_file():
        parser.error("session must be an existing regular file")
    counts = Counter()
    malformed = []
    call_ids, result_ids = set(), set()
    physical_lines = in_range = 0
    try:
        with args.session.open("rb") as source:
            for line_no, raw in enumerate(source, 1):
                physical_lines = line_no
                if line_no < args.start_line or (args.end_line is not None and line_no > args.end_line):
                    continue
                in_range += 1
                if not raw.strip():
                    counts["blank"] += 1
                    continue
                try:
                    entry = json.loads(raw)
                    if not isinstance(entry, dict):
                        raise ValueError("not an object")
                    event, cls = extract(entry)
                except (ValueError, UnicodeError, TypeError):
                    counts["malformed"] += 1
                    if len(malformed) < 30:
                        malformed.append(line_no)
                    continue
                counts[cls] += 1
                if event is None:
                    continue
                eid = event.get("call_id")
                if isinstance(eid, str):
                    if event["kind"] == "tool_call":
                        call_ids.add(eid)
                    elif event["kind"] == "tool_result":
                        result_ids.add(eid)
                if not args.inspect:
                    emit({"source_line": line_no, "timestamp": entry.get("timestamp"), **event})
    except OSError as exc:
        print(f"Read failed: {exc.strerror or 'I/O error'}", file=sys.stderr)
        return 1
    emitted = sum(n for k, n in counts.items() if k in {"message", "tool_call", "tool_result"}
                  or k.startswith("supplemental_event:"))
    emit({"kind": "coverage", "total_physical_lines": physical_lines,
          "selected_lines": in_range, "start_line": args.start_line,
          "end_line": min(args.end_line or physical_lines, physical_lines),
          "recognized_events": emitted, "counts": dict(sorted(counts.items())),
          "first_malformed_line_numbers": malformed,
          "calls_without_result_in_range": len(call_ids - result_ids),
          "results_without_call_in_range": len(result_ids - call_ids),
          "inspect_only": args.inspect,
          "note": "Supplemental events can duplicate primary events. Unmatched calls may span ranges; outputs are not automatically redacted. No recognized event text is truncated."})
    if not emitted:
        print("No supported Codex evidence events in selected range; check file format/range.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
