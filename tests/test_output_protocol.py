"""Exercise the review writer and verifier with synthetic evidence only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

DEFAULT_SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "kernel-experience-distillation" / "scripts" / "write_review.py"
)
SCRIPT = Path(os.environ.get("REVIEW_SCRIPT", str(DEFAULT_SCRIPT))).resolve()


def review():
    return {
        "schema_version": "1.0", "language": "zh", "mode": "current-session",
        "summary": "长序列收益待复验。",
        "sources": [{"id": "C", "kind": "visible", "coverage": "partial",
                     "scope": "Visible benchmark", "gaps": ["Earlier turns unavailable"]}],
        "experiments": [{
            "id": "E1", "source": "C", "locations": ["C:T3"], "run": "R1",
            "case": "GPU-X | KV=32768", "change": "Split KV in four", "build": "pass",
            "correctness": "pass", "evidence": "measured", "comparable": True,
            "metric": "latency", "unit": "us", "baseline": 42.5, "result": 28.1,
        }],
        "experiences": [{
            "id": "K1", "title": "Try split4 for long KV", "category": "optimization",
            "applicability": {"operator": "decode", "hardware": "GPU-X", "shapes": ["KV=32768"]},
            "trigger": "Long KV", "action": "Try split4", "mechanism": "Possible CTA gain",
            "experiment_ids": ["E1"], "validation_steps": ["Check correctness and median latency"],
            "rollback_condition": "No stable gain", "confidence": "observed-once",
            "status": "candidate", "rationale": "One correct paired run",
        }],
    }


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bundle = self.root / "review-01"
        self.write = ("-", "--output-dir", self.root, "--run-id", self.bundle.name)

    def cli(self, *args, data=None, valid=True):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)],
                                input=json.dumps(data) if data is not None else "",
                                cwd=self.root, text=True, capture_output=True)
        self.assertEqual(result.returncode == 0, valid, result.stderr or result.stdout)
        if valid:
            return json.loads(result.stdout)
        self.assertNotIn('Traceback', result.stderr)

    def read(self, path):
        return (self.bundle / path).read_text(encoding="utf-8")

    def test_current_session_bundle(self):
        self.cli(*self.write, data=review())
        self.cli("--verify", self.bundle)
        experiments = json.loads(self.read("experiments.json"))
        lessons = json.loads(self.read("experiences.yaml"))
        for doc in (experiments, lessons):
            self.assertEqual((doc["schema_version"], doc["run_id"]), ("1.0", "review-01"))
        row = experiments["experiments"][0]
        self.assertAlmostEqual(row["speedup"], 42.5 / 28.1)
        self.assertEqual(row["outcome"], "success")
        self.assertEqual(lessons["experiences"][0]["experiment_ids"], [row["id"]])
        report = self.read("report.md")
        for text in ("长序列收益", "C:T3", "Earlier turns unavailable", r"GPU-X \| KV=32768"):
            self.assertIn(text, report)
        self.assertTrue(self.read("candidate-skill/SKILL.md").startswith("---\n"))

    def test_file_mode_throughput_and_counterexample(self):
        data = review()
        data.update(mode="session-file", sources=[dict(id="S1", kind="jsonl",
                    coverage="complete", scope="L1-20", total_lines=20)])
        exp = data["experiments"][0]
        exp.update(source="S1", locations=["S1:L1-5"], metric="throughput",
                   unit="tokens/s", baseline=100, result=150)
        data["experiments"].append(dict(exp, id="E2", case="KV=512", locations=["S1:L8-14"], result=90))
        data["experiences"][0]["counterexample_ids"] = ["E2"]
        self.cli(*self.write, data=data)
        rows = json.loads(self.read("experiments.json"))["experiments"]
        self.assertEqual([(e["outcome"], e["speedup"]) for e in rows],
                         [("success", 1.5), ("regression", 0.9)])
        self.assertIn("E2", self.read("candidate-skill/SKILL.md"))
        exp["locations"] = ["S1:L13-21"]
        self.cli("-", "--check-only", data=data, valid=False)

    def test_multi_session_replication_and_duplicate_sources(self):
        data = review()
        data.update(mode="multi-session", synthesis="Independent runs, one duplicate file.")
        src = dict(id="S1", kind="jsonl", scope="L1-8", coverage="complete", total_lines=8)
        data["sources"].extend([src, dict(src, id="S2", duplicate_of="S1")])
        second = dict(data["experiments"][0], id="E2", source="S1", locations=["S1:L3-5"])
        data["experiments"].append(second)
        data["experiences"][0].update(experiment_ids=["E1", "E2"], confidence="replicated")
        self.cli("-", "--check-only", data=data, valid=False)  # shared run ID
        second["run"] = "R2"
        self.cli(*self.write, data=data)
        self.assertIn(data["synthesis"], self.read("report.md"))
        second.update(source="S2", locations=["S2:L3"])
        self.cli("-", "--check-only", data=data, valid=False)

    def test_invalid_comparisons_cannot_enter_draft(self):
        data = review()
        exp = data["experiments"][0]
        cases = [{"correctness": "fail"}, {"correctness": "unknown"}, {"comparable": False},
                 {"evidence": "reported"}, {"result": None}]
        for case in cases:
            with self.subTest(case=case):
                invalid = dict(data, experiments=[dict(exp, **case)])
                self.cli("-", "--check-only", data=invalid, valid=False)
        data["experiments"] = [dict(exp, id=f"E{i}", **case) for i, case in enumerate(cases, 1)]
        data["experiences"][0].update(confidence="contradicted", status="needs-verification")
        self.cli(*self.write, data=data)
        rows = json.loads(self.read("experiments.json"))["experiments"]
        self.assertEqual(rows[0]["outcome"], "correctness-failure")
        self.assertTrue(all(row["speedup"] is None for row in rows))
        self.assertFalse(self.read("candidate-skill/SKILL.md").startswith("---"))

    def test_reject_bad_data_before_writing(self):
        data = review()
        exp, lesson = data["experiments"][0], data["experiences"][0]
        bad = [{"schema_version": "99"}, {"experiments": [exp, exp]},
               {"experiences": [dict(lesson, experiment_ids=["E404"])]},
               {"experiments": [dict(exp, locations=["C:L3"])]}]
        bad.extend({"experiments": [dict(exp, result=x)]} for x in (False, 0, float("inf")))
        for case in bad:
            with self.subTest(case=case):
                self.cli(*self.write, data=dict(data, **case), valid=False)
        self.cli("-", "--check-only", data=data)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_default_output_and_bundled_example(self):
        first = self.cli("-", data=review())
        second = self.cli("-", data=review())
        self.assertEqual(first["status"], "written-and-verified")
        self.assertNotEqual(first["run_id"], second["run_id"])
        for receipt in (first, second):
            directory = Path(receipt["directory"])
            self.assertEqual(directory.parent, self.root.resolve() / "distillation")
            self.assertEqual(self.cli("--verify", directory)["draft_rules"], 1)
        example = SCRIPT.parents[1] / "references" / "example-review.json"
        receipt = self.cli(example, "--check-only")
        self.assertEqual((receipt["experiments"], receipt["experiences"], receipt["draft_rules"]),
                         (3, 2, 1))

    def test_unsafe_destinations_and_conflicting_observations(self):
        for bad_id in ("../escape", "..", "/tmp", "folder/sub"):
            self.cli("-", "--run-id", bad_id, data=review(), valid=False)
        self.cli("-", "--output-dir", self.root / ".agents/skills", data=review(), valid=False)
        redirect = self.root / "link"
        if os.name == "posix":
            redirect.symlink_to(self.root, target_is_directory=True)
            self.cli("-", "--output-dir", redirect, data=review(), valid=False)
            redirect.unlink()
        data = review()
        data["experiments"].append(dict(data["experiments"][0], id="E2", run="R2", result=55))
        data["experiences"][0]["counterexample_ids"] = ["E2"]
        self.cli(*self.write, data=data, valid=False)
        self.assertEqual(list(self.root.iterdir()), [])
        data["experiences"][0].update(status="needs-verification", confidence="contradicted")
        self.assertEqual(self.cli(*self.write, data=data)["draft_rules"], 0)

    def test_unexecuted_and_failed_build(self):
        data = review()
        exp = data["experiments"][0]
        data["experiences"] = []
        data["experiments"] = [
            dict(exp, id="E1", evidence="planned", build="not-run", result=None, correctness="not-run"),
            dict(exp, id="E2", build="fail", result=None, correctness="unknown"),
            dict(exp, id="E3", result=42.5),
        ]
        self.cli(*self.write, data=data)
        rows = json.loads(self.read("experiments.json"))["experiments"]
        self.assertEqual([(e["outcome"], e["speedup"]) for e in rows],
                         [("not-run", None), ("build-failure", None), ("unchanged", 1.0)])

    def test_collision_and_tampering(self):
        self.cli(*self.write, data=review())
        self.cli(*self.write, data=dict(review(), summary="Overwrite"), valid=False)
        self.assertIn("长序列收益", self.read("report.md"))
        self.cli("--verify", self.bundle)
        for path in ("experiments.json", "experiences.yaml", "report.md", "candidate-skill/SKILL.md"):
            file = self.bundle / path
            original = self.read(path)
            if path.endswith(".json"):
                modified = json.loads(original)
                modified["experiments"][0]["speedup"] = 999
                modified = json.dumps(modified)
            else:
                modified = original.replace("review-01", "wrong-id") if path.endswith(".yaml") else "tampered"
            file.write_text(modified, encoding="utf-8")
            self.cli("--verify", self.bundle, valid=False)
            file.write_text(original, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
