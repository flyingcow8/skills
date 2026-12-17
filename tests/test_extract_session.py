"""Regression tests for the local Codex session extractor using synthetic logs."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

DEFAULT_SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "kernel-experience-distillation" / "scripts" / "extract_session.py"
)
SCRIPT = Path(os.environ.get("EXTRACT_SESSION_SCRIPT", str(DEFAULT_SCRIPT)))


def response(subtype, **fields):
    return {"type": "response_item", "payload": {"type": subtype, **fields}}


class ExtractSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        directory = Path(self.tmp.name)
        self.a, self.b = directory / "a.jsonl", directory / "b.jsonl"
        self.a.write_text("\n".join(json.dumps(r) for r in [
            response("message", role="user", content=[{"type": "input_text", "text": "Synthetic tune"}]),
            response("function_call", call_id="shared-id", name="bench", arguments="{}"),
            response("reasoning", summary=[{"text": "EXCLUDED_REASONING"}]),
            response("message", role="developer", content=[{"type": "input_text", "text": "EXCLUDED_DEV"}]),
            response("function_call_output", call_id="shared-id", output="PASS; 28.1 us"),
            {"type": "event_msg", "payload": {"type": "exec_command_end",
                "call_id": "shared-id", "aggregated_output": "PASS; 28.1 us"}},
        ]) + "\n{malformed\n")
        self.b.write_text("\n".join(json.dumps(r) for r in [
            response("function_call_output", call_id="shared-id", output="FAIL; 8.0 us"),
            response("custom_tool_call", call_id="patch-id", name="apply_patch", input="fake patch"),
            response("custom_tool_call_output", call_id="patch-id", output="patch applied"),
        ]) + "\n")

    def parse(self, *args, exit_code=0):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, exit_code, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()], result

    def test_single_source_and_exclusions(self):
        rows, result = self.parse(self.a)
        self.assertNotIn("EXCLUDED_REASONING", result.stdout)
        self.assertNotIn("EXCLUDED_DEV", result.stdout)
        self.assertTrue(all(row["source"] == "S1" for row in rows))
        coverage = rows[-1]
        self.assertEqual(coverage["counts"]["malformed"], 1)
        self.assertEqual(coverage["first_malformed_line_numbers"], [7])
        self.assertEqual(coverage["calls_without_result_in_range"], 0)
        self.assertEqual(coverage["results_without_call_in_range"], 0)
        self.assertIn("PASS; 28.1 us", result.stdout)

    def test_chunks_reassemble_without_dropping_events(self):
        whole, _ = self.parse(self.a)
        first, _ = self.parse(self.a, "--end-line", 3)
        second, _ = self.parse(self.a, "--start-line", 4)
        self.assertEqual(first[:-1] + second[:-1], whole[:-1])
        self.assertEqual(first[-1]["calls_without_result_in_range"], 1)
        self.assertEqual(second[-1]["results_without_call_in_range"], 1)

    def test_multi_source_alias_and_call_ids_are_isolated(self):
        rows, _ = self.parse(self.a, self.b)
        summary = rows[-1]
        coverage = {row["source"]: row for row in rows if row["kind"] == "coverage"}
        self.assertEqual(summary["kind"], "multi_source_coverage")
        self.assertEqual(summary["sources_with_evidence"], ["S1", "S2"])
        self.assertEqual(coverage["S1"]["results_without_call_in_range"], 0)
        self.assertEqual(coverage["S2"]["results_without_call_in_range"], 1)
        self.assertFalse(summary["exact_copies"])
        self.assertTrue(any(row.get("output") == "FAIL; 8.0 us" and row["source"] == "S2"
                            for row in rows))

    def test_inspection_emits_only_coverage(self):
        rows, result = self.parse(self.a, self.b, "--inspect")
        self.assertEqual([row["kind"] for row in rows], ["coverage", "coverage", "multi_source_coverage"])
        self.assertNotIn("28.1 us", result.stdout)
        self.assertNotIn("fake patch", result.stdout)
        self.assertTrue(all(row["inspect_only"] for row in rows))

    def test_byte_identical_files_not_independent(self):
        copy = self.a.parent / "copy.jsonl"
        shutil.copyfile(self.a, copy)
        rows, _ = self.parse(self.a, copy, "--inspect")
        self.assertEqual(rows[1]["exact_copy_of"], "S1")
        self.assertEqual(rows[-1]["exact_copies"], {"S2": "S1"})

    def test_duplicate_file_path_rejected(self):
        rows, result = self.parse(self.a, self.a, exit_code=2)
        self.assertEqual(rows, [])
        self.assertIn("same file", result.stderr)

    def test_invalid_paths_and_ranges(self):
        _, result = self.parse(self.a, self.a.parent / "missing.jsonl", exit_code=2)
        self.assertIn("S2", result.stderr)
        _, result = self.parse(self.a, self.b, "--end-line", 3, exit_code=2)
        self.assertIn("single file", result.stderr)
        _, result = self.parse(self.a, "--start-line", 0, exit_code=2)
        self.assertIn("start-line", result.stderr)

    def test_empty_source_does_not_hide_other_sources(self):
        empty = self.a.parent / "empty.jsonl"
        empty.write_text("")
        rows, _ = self.parse(self.a, empty, "--inspect", exit_code=2)
        self.assertEqual(rows[-1]["sources_with_evidence"], ["S1"])
        self.assertEqual(rows[-1]["sources_without_evidence"], ["S2"])


if __name__ == "__main__":
    unittest.main()
