"""Structural regressions and declarative route scenarios; no sentence matching."""
from pathlib import Path
import importlib.util
import shutil
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("validate_wf", ROOT / "scripts/validate_wf.py")
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "package"
        shutil.copytree(ROOT, self.root, ignore=lambda directory, names:
                        [name for name in names if name.startswith(".") or name == "__pycache__"])

    def tearDown(self):
        self.temp.cleanup()

    def test_installed_structure(self):
        self.assertEqual(validator.validate(self.root), [])

    def test_equivalent_policy_rewording_does_not_break_structure(self):
        policy = self.root / "_shared/consent-policy.md"
        policy.write_text(policy.read_text().replace(
            "Treat changes to visible or interactive product behavior as UI changes",
            "Visible or interactive product changes count as UI changes"))
        self.assertEqual(validator.validate(self.root), [])

    def test_every_public_route_exists_and_has_exactly_one_owner(self):
        router = self.root / "wf/SKILL.md"
        original = router.read_text()
        for command in validator.COMMANDS:
            with self.subTest(command=command):
                line = next(line for line in original.splitlines() if line.startswith("| `$wf " + command + "` |"))
                router.write_text(original.replace(line, ""))
                self.assertTrue(validator.validate(self.root))
        router.write_text(original)
        line = next(line for line in original.splitlines() if line.startswith("| `$wf verify` |"))
        router.write_text(original.replace(line, line + "\n" + line))
        self.assertTrue(validator.validate(self.root))

    def test_each_safety_owner_is_required_and_relocation_is_unique(self):
        path = self.root / "_shared/phase-lifecycle.md"
        original = path.read_text()
        for rule in validator.RULES:
            with self.subTest(rule=rule):
                line = next(line for line in original.splitlines() if line.startswith("| " + rule + " |"))
                path.write_text(original.replace(line, ""))
                self.assertTrue(validator.validate(self.root))
        path.write_text(original)
        line = next(line for line in original.splitlines() if line.startswith("| consent |"))
        path.write_text(original.replace(line, line + "\n" + line))
        self.assertTrue(validator.validate(self.root))

    def test_missing_anchor_empty_owner_and_bad_link_fail(self):
        path = self.root / "_shared/phase-lifecycle.md"
        original = path.read_text()
        path.write_text(original.replace("consent-policy.md#incidental-ui-changes", "consent-policy.md#missing"))
        self.assertTrue(validator.validate(self.root))
        path.write_text(original)
        policy = self.root / "_shared/consent-policy.md"
        policy.write_text(policy.read_text().split("## Incidental UI changes")[0] +
                          "## Incidental UI changes\n\nplaceholder\n")
        self.assertTrue(validator.validate(self.root))

    def test_missing_event_invalid_mode_and_unknown_action_fail(self):
        path = self.root / "_shared/phase-lifecycle.md"
        original = path.read_text()
        for event in validator.EVENTS:
            with self.subTest(event=event):
                line = next(line for line in original.splitlines() if line.startswith("| " + event + " |"))
                path.write_text(original.replace(line, ""))
                self.assertTrue(validator.validate(self.root))
        path.write_text(original.replace("| discovery-complete | full |", "| discovery-complete | surprise |"))
        self.assertTrue(validator.validate(self.root))
        path.write_text(original.replace("| plan | false |", "| missing-action | false |"))
        self.assertTrue(validator.validate(self.root))

    def test_direct_entries_and_check_operations_remain_available(self):
        for skill in validator.DISCIPLINES:
            with self.subTest(skill=skill):
                path = self.root / ("wf-" + skill) / "SKILL.md"
                original = path.read_text()
                path.unlink()
                self.assertTrue(validator.validate(self.root))
                path.write_text(original)
        path = self.root / "wf-check/SKILL.md"
        original = path.read_text()
        for operation in validator.OPERATIONS:
            line = next(line for line in original.splitlines() if line.startswith("| " + operation + " |"))
            path.write_text(original.replace(line, ""))
            self.assertTrue(validator.validate(self.root))
        path.write_text(original)

    def test_missing_helper_or_invalid_python_fails(self):
        helper = self.root / "scripts/wf_evidence.py"
        helper.write_text("def invalid(:")
        self.assertTrue(validator.validate(self.root))
        helper.unlink()
        self.assertTrue(validator.validate(self.root))

    def test_workspace_requires_public_preflight_entry(self):
        helper = self.root / "scripts/wf_workspace.py"
        helper.write_text('"""Missing public API."""\n')
        self.assertTrue(validator.validate(self.root))


class TransitionScenarios(unittest.TestCase):
    def setUp(self):
        source = (ROOT / "_shared/phase-lifecycle.md").read_text()
        self.rows = {r[0]: r[1:] for r in validator.table(source, "Event")}

    def test_routes_and_safety_conditions(self):
        cases = [
            ("git-unavailable", "any", {"git-preflight-failed"}, "blocked", "true"),
            ("discovery-complete", "full", {"decisions-settled", "no-blockers"}, "plan", "false"),
            ("plan-complete", "full", {"valid-vertical-tasks"}, "implement", "false"),
            ("light-ready", "light", {"one-valid-task", "no-blockers"}, "implement", "false"),
            ("discussion-accepted", "full", {"accepted-decision"}, "discovery", "false"),
            ("prototype-accepted", "full", {"human-verdict-recorded"}, "discovery", "false"),
            ("prototype-awaiting", "full", {"human-verdict-missing"}, "await-user", "true"),
            ("wayfinder-complete", "full", {"validated-origin-handoff"}, "discovery", "false"),
            ("tasks-blocked", "any", {"unfinished-tasks", "no-ready-task"}, "blocked", "true"),
            ("tasks-complete", "any", {"all-tasks-done-or-deferred", "no-blockers"}, "verify", "false"),
            ("verify-risk-accepted", "any", {"explicit-nonblocking-risk-acceptance"}, "review", "false"),
            ("verify-risk-unaccepted", "any", {"risk-acceptance-missing"}, "await-user", "true"),
            ("review-fail", "any", {"closed-barrier", "quality-budget-available"}, "fix", "false"),
            ("review-pass", "any", {"complete-barrier", "no-blockers"}, "check", "false"),
            ("review-incomplete", "any", {"incomplete-review"}, "stop", "true"),
            ("quality-exhausted", "any", {"fifth-cycle-without-pass"}, "retry_exhausted", "true"),
            ("recovery", "any", {"exact-owned-journal", "known-operation"}, "recovery", "false"),
            ("ready-registered", "any", {"registered", "current-readiness"}, "integrate", "false"),
            ("ready-legacy", "any", {"legacy", "valid-closeout-journal"}, "finalize", "false"),
            ("integration-published", "any", {"proved-result-commit", "reconciled-source"}, "finalize", "false"),
        ]
        for event, mode, conditions, action, stop in cases:
            with self.subTest(event=event):
                actual_mode, actual_conditions, actual_action, actual_stop = self.rows[event]
                self.assertEqual((actual_mode, actual_action, actual_stop), (mode, action, stop))
                self.assertLessEqual(conditions, set(actual_conditions.split(",")))


if __name__ == "__main__":
    unittest.main()
