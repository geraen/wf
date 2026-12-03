"""Exercise the shadow review CLI against frozen reports and independent ledgers."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class ReviewShadowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, capture_output=True)
        self.scope = self.root / "scope.json"
        self.scope.write_text(json.dumps({"schema": 1, "candidate": ["source"], "context": []}))
        (self.root / "source").write_text("candidate")
        self.snapshot = self.make_snapshot()
        self.report_path = self.root / "REVIEW.md"
        self.run_path = self.root / "REVIEW_RUN.json"
        self.summary = {
            "schema": 1, "run_id": "fixture", "epoch": 1, "mode": "full",
            "input_sha256": self.snapshot["sha256"], "diff_sha256": "a" * 64,
            "verdict": "pass", "truncated": False,
            "coverage": {axis: {"action": "full", "status": "complete", "evidence": axis}
                         for axis in ("spec", "standards", "security_regression")},
            "findings": {}, "accepted_risks": [], "verifier": None,
        }

    def make_snapshot(self):
        return json.loads(subprocess.check_output([
            sys.executable, str(SCRIPTS / "wf_evidence.py"), "snapshot", "--root", str(self.root), "--scope", str(self.scope),
        ], text=True, timeout=10))

    def write(self, expected=None, embedded=None):
        evidence = json.dumps(self.snapshot if embedded is None else embedded)
        self.report_path.write_text(f"# Review\n\n```wf-evidence\n{evidence}\n```\n\n"
                                    f"```wf-review\n{json.dumps(self.summary)}\n```\n")
        self.run_path.write_text(json.dumps({"review_shadow": self.summary if expected is None else expected}))

    def check(self, error=None):
        files = (self.report_path, self.run_path)
        before = [path.read_bytes() for path in files]
        result = subprocess.run([sys.executable, str(SCRIPTS / "wf_review_shadow.py"), "--report",
                                 str(self.report_path), "--run", str(self.run_path)],
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2 if error else 0, result.stdout + result.stderr)
        output = json.loads(result.stdout)
        self.assertEqual(output["status"], "invalid" if error else "valid")
        self.assertGreaterEqual(output["elapsed_ms"], 0)
        if error:
            self.assertIn(error, output["error"])
        self.assertEqual([path.read_bytes() for path in files], before)

    def test_clean_full_and_light_reuse(self):
        self.write()
        self.check()
        self.summary["mode"] = "light"
        self.summary["coverage"].pop("security_regression")
        self.summary["coverage"]["spec"]["action"] = "reuse"
        self.write()
        self.check()

    def test_foreign_identity_and_inconsistent_verdict(self):
        for field, value in (("run_id", "old"), ("epoch", 2), ("diff_sha256", "b" * 64), ("verdict", "fail")):
            with self.subTest(field=field):
                expected = deepcopy(self.summary)
                expected[field] = value
                self.write(expected)
                self.check(f"run ledger mismatch: {field}")

    def test_stale_snapshot_and_tampered_snapshot(self):
        (self.root / "source").write_text("previous candidate")
        previous = self.make_snapshot()
        self.write(embedded=previous)
        self.check("snapshot differ")
        old_summary = deepcopy(self.summary)
        self.summary["input_sha256"] = previous["sha256"]
        self.write(expected=old_summary, embedded=previous)
        self.check("run ledger mismatch: input_sha256")
        previous["entries"][0]["sha256"] = "b" * 64
        self.write(embedded=previous)
        self.check("snapshot digest mismatch")
        previous["entries"][0]["type"] = []
        self.write(embedded=previous)
        self.check("unhashable type")

    def test_required_axes_and_degraded_verdicts(self):
        expected = deepcopy(self.summary)
        axis = self.summary["coverage"].pop("security_regression")
        self.write(expected)
        self.check("run ledger mismatch: coverage")
        self.write()
        self.check("requires Security/Regression")
        self.summary["coverage"]["security_regression"] = axis
        for status in ("timeout", "incomplete", "missing"):
            with self.subTest(status=status):
                axis.update(status=status, evidence=None)
                self.summary["verdict"] = "pass"
                self.write()
                self.check("passing verdict with incomplete")
                self.summary["verdict"] = "incomplete"
                self.write()
                self.check()

    def test_full_verifier_covers_optional_and_closed_findings(self):
        self.summary["findings"] = {"REC": {"class": "optional", "state": "confirmed"},
                                    "OLD": {"class": "blocker", "state": "resolved"}}
        self.write()
        self.check("required verifier incomplete or missing")
        self.summary["verifier"] = {"status": "complete", "results": {"REC": "confirmed"}}
        self.write()
        self.check("verifier coverage incomplete")
        self.summary["verifier"]["results"]["OLD"] = "confirmed"
        self.write()
        self.check()
        self.summary["findings"]["OLD"]["state"] = "reopened"
        self.write()
        self.check("passing verdict with blocker")

    def test_concrete_risk_requires_explicit_acceptance(self):
        self.summary.update(verdict="pass_with_accepted_risk", findings={"RISK": {"class": "risk", "state": "confirmed"}},
                            verifier={"status": "complete", "results": {"RISK": "confirmed"}})
        self.write()
        self.check("risk acceptance")
        self.summary["accepted_risks"] = ["RISK"]
        self.write()
        self.check()
        self.summary["findings"]["RISK"]["state"] = "reopened"
        self.write()
        self.check()

    def test_missing_or_ambiguous_review_block(self):
        self.write()
        report = self.report_path.read_text()
        block = report[report.index("```wf-review"):]
        for content in (report.removesuffix(block), report + "\n" + block):
            self.report_path.write_text(content)
            self.check("expected one wf-review JSON block")
        self.report_path.write_text(report.replace('"schema": 1, "run_id"', '"schema": 1, "schema": 1, "run_id"'))
        self.check("duplicate JSON key")


if __name__ == "__main__":
    unittest.main()
