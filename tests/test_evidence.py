"""Read-only evidence CLI exercised against disposable files and Git repositories."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/wf_evidence.py"


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name).resolve()
        self.root = self.directory / "repo"
        self.root.mkdir()
        # Own the Git boundary: cloud temp roots may contain unrelated or broken
        # .git metadata. Never inherit its tracking/ignore state in fixtures.
        self.git("init")
        self.scope = self.write("scope.json", {"schema": 1, "candidate": ["a"], "context": []})
        (self.root / "a").write_bytes(b"\x00\xffbinary\n")

    def tearDown(self):
        self.temp.cleanup()

    def write(self, name, value):
        path = self.directory / name
        path.write_text(json.dumps(value))
        return path

    def cli(self, *args, code=0, env=None):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                                text=True, capture_output=True, env=env, timeout=10)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def snapshot(self, root=None):
        return self.cli("snapshot", "--root", root or self.root, "--scope", self.scope)

    def wayfinder_fixture(self):
        folder = self.root / ".wf/wayfinders/seo"
        (folder / "decisions").mkdir(parents=True)
        for name in ("001-a.md", "002-b.md", "003-c.md"):
            (folder / "decisions" / name).write_text(name + "\n")
        map_ = folder / "MAP.md"
        map_.write_text("""# Map

## Decision index

### Decision → Issues

- [decisions/001-a.md](decisions/001-a.md) — accepted → #1
- [decisions/002-b.md](decisions/002-b.md) — accepted → all
- [decisions/003-c.md](decisions/003-c.md) — accepted → none (outside scope)

### Issue → Decisions

| Issue | Задача | Решения | Следующий шаг |
|---|---|---|---|
| #1 | S1 | `decisions/001-a.md`, `decisions/002-b.md` | `$wf #1` |
| #2 | S2 | `decisions/002-b.md` | `$wf #2` |
""")
        return map_

    def wayfinder(self, map_, *extra, code=0, backend="github"):
        return self.cli("wayfinder-check", "--root", self.root,
                        "--map", map_.relative_to(self.root), "--backend", backend,
                        *extra, code=code)

    def test_wayfinder_checks_complete_index_and_exact_selected_hashes(self):
        map_ = self.wayfinder_fixture()
        results = self.wayfinder(map_, "--task", "issue:1")
        self.assertEqual(results["status"], "valid")
        self.assertEqual((results["record_count"], results["item_count"], results["association_count"]),
                         (3, 2, 3))
        self.assertEqual(set(results["decisions"]), {"decisions/001-a.md", "decisions/002-b.md"})
        self.assertEqual(results["map_sha256"], hashlib.sha256(map_.read_bytes()).hexdigest())
        for path, sha in results["decisions"].items():
            self.assertEqual(sha, hashlib.sha256((map_.parent / path).read_bytes()).hexdigest())
        self.assertEqual(len(self.wayfinder(map_)["decisions"]), 3)
        self.assertEqual(self.wayfinder(map_, "--task", "issue:999", code=2)["status"], "blocked")
        self.assertEqual(self.wayfinder(map_, "--task", "legacy:1", code=2)["status"], "blocked")
        self.assertEqual(self.wayfinder(map_, backend="local", code=2)["status"], "unsupported")

    def test_wayfinder_rejects_omission_conflict_duplicate_and_missing_record(self):
        map_ = self.wayfinder_fixture()
        original = map_.read_text()
        changes = [
            original.replace("- [decisions/003-c.md](decisions/003-c.md) — accepted → none (outside scope)\n", ""),
            original.replace("`decisions/001-a.md`, `decisions/002-b.md`", "`decisions/002-b.md`"),
            original.replace("→ #1", "→ #1, #1"),
            original.replace("| #2 |", "| #1 |"),
            original.replace("`decisions/001-a.md`,", "`../outside.md`,"),
            original.replace("## Decision index", "## No index"),
            original.replace("→ #1", "→ none"),
            original.replace("→ #1", "→ #999"),
        ]
        for content in changes:
            with self.subTest(content=content):
                map_.write_text(content)
                self.assertEqual(self.wayfinder(map_, code=2)["status"], "blocked")
        map_.write_text(original)
        (map_.parent / "decisions/003-c.md").unlink()
        self.assertEqual(self.wayfinder(map_, code=2)["status"], "blocked")

    def test_wayfinder_checks_path_safety_and_unrecognized_layout(self):
        map_ = self.wayfinder_fixture()
        outside = self.directory / "secret"
        outside.write_text("must not be read")
        decision = map_.parent / "decisions/001-a.md"
        decision.unlink()
        decision.symlink_to(outside)
        self.assertEqual(self.wayfinder(map_, code=2)["status"], "blocked")
        decision.unlink()
        decision.write_text("record")
        original = map_.read_text()
        map_.write_text(original.replace("### Decision → Issues", "### Custom layout"))
        self.assertEqual(self.wayfinder(map_, code=2)["status"], "unsupported")
        map_.write_text(original.replace("| Issue | Задача | Решения | Следующий шаг |",
                                         "| Issue | Task | Decisions | Next |"))
        self.assertEqual(self.wayfinder(map_, code=2)["status"], "unsupported")
        map_.write_text(original.replace(" — accepted → ", " — accepted -> "))
        self.assertEqual(self.wayfinder(map_, code=2)["status"], "unsupported")
        map_.write_text(original)
        (map_.parent / "decisions/004.md").write_text("ambiguous numbered file")
        self.assertEqual(self.wayfinder(map_, code=2)["status"], "blocked")
        self.cli("wayfinder-check", "--root", self.root, "--map", "../MAP.md",
                 "--backend", "github", code=2)
        link = self.root / ".wf/wayfinders/linked"
        link.symlink_to(map_.parent, target_is_directory=True)
        self.cli("wayfinder-check", "--root", self.root,
                 "--map", ".wf/wayfinders/linked/MAP.md", "--backend", "github", code=2)

    def test_wayfinder_saved_handoff_drift_and_membership(self):
        map_ = self.wayfinder_fixture()
        results = self.wayfinder(map_, "--task", "issue:2")
        saved = ["--task", "issue:2", "--expected-map", results["map_sha256"]]
        self.assertEqual(self.wayfinder(map_, *saved, code=2)["status"], "blocked")
        for path, sha in results["decisions"].items():
            saved.extend(["--expected-decision", path+"="+sha])
        self.assertEqual(self.wayfinder(map_, *saved)["status"], "valid")
        decision = map_.parent / "decisions/002-b.md"
        decision.write_text("changed")
        self.assertIn("decision SHA-256 changed", self.wayfinder(map_, *saved, code=2)["reason"])
        decision.write_text("002-b.md\n")
        map_.write_text(map_.read_text()+"\n")
        self.assertIn("map SHA-256 changed", self.wayfinder(map_, *saved, code=2)["reason"])

    def test_binary_content_and_cross_root_identity(self):
        first = self.snapshot()
        other = self.directory / "other"
        other.mkdir()
        subprocess.run(["git", "-C", str(other), "init"], check=True, capture_output=True)
        (other / "a").write_bytes((self.root / "a").read_bytes())
        os.chmod(other / "a", (self.root / "a").stat().st_mode & 0o777)
        self.assertEqual(first["sha256"], self.snapshot(other)["sha256"])
        self.assertEqual(first["entries"][0]["sha256"], hashlib.sha256(b"\x00\xffbinary\n").hexdigest())

    def test_compare_detects_content_permissions_and_scope_changes(self):
        baseline = self.write("baseline.json", self.snapshot())
        args = ("compare", "--snapshot", baseline, "--root", self.root, "--scope", self.scope)
        self.assertEqual(self.cli(*args)["status"], "unchanged")
        (self.root / "a").chmod(0o755)
        result = self.cli(*args, code=2)
        self.assertEqual(result["changes"][0]["path"], "a")
        self.assertIn("mode", result["changes"][0]["fields"])
        (self.root / "a").unlink()
        self.assertEqual(self.cli(*args, code=2)["changes"][0]["after"]["type"], "missing")
        (self.root / "new").write_text("new")
        self.scope.write_text(json.dumps({"schema": 1, "candidate": ["a", "new"], "context": []}))
        self.assertEqual({x["path"] for x in self.cli(*args, code=2)["changes"]}, {"a", "new"})

    def test_symlink_hashes_target_without_following_it(self):
        (self.root / "a").unlink()
        (self.root / "a").symlink_to("/outside/private")
        entry = self.snapshot()["entries"][0]
        self.assertEqual(entry["type"], "symlink")
        self.assertEqual(entry["target"], "/outside/private")
        self.assertEqual(entry["sha256"], hashlib.sha256(b"/outside/private").hexdigest())

    def test_unsafe_ambiguous_and_unknown_scope_is_rejected(self):
        (self.root / "link").symlink_to(self.directory, target_is_directory=True)
        for paths in (["../escape"], ["/absolute"], ["a", "a"], ["link/secret"], ["a/../a"]):
            self.scope.write_text(json.dumps({"schema": 1, "candidate": paths, "context": []}))
            self.cli("snapshot", "--root", self.root, "--scope", self.scope, code=2)
        self.scope.write_text('{"schema": 99, "candidate": [], "context": []}')
        self.cli("snapshot", "--root", self.root, "--scope", self.scope, code=2)

    def test_tampered_snapshot_is_rejected(self):
        value = self.snapshot()
        value["entries"][0]["sha256"] = "0" * 64
        baseline = self.write("baseline.json", value)
        self.cli("compare", "--snapshot", baseline, "--root", self.root, "--scope", self.scope, code=2)

    def test_markdown_evidence_is_readable_once_and_duplicate_blocks_fail(self):
        content = "# Verification\n\n```wf-evidence\n" + json.dumps(self.snapshot()) + "\n```\n"
        report = self.directory / "VERIFY.md"
        report.write_text(content)
        args = ("compare", "--snapshot", report, "--root", self.root, "--scope", self.scope)
        self.assertEqual(self.cli(*args)["status"], "unchanged")
        report.write_text(content + content)
        self.cli(*args, code=2)

    def test_context_change_and_role_change_invalidate_evidence(self):
        (self.root / "guide").write_text("accepted behavior")
        self.scope.write_text(json.dumps({"schema": 1, "candidate": ["a"], "context": ["guide"]}))
        baseline = self.write("baseline.json", self.snapshot())
        args = ("compare", "--snapshot", baseline, "--root", self.root, "--scope", self.scope)
        (self.root / "guide").write_text("different requirement")
        self.assertEqual(self.cli(*args, code=2)["changes"][0]["path"], "guide")
        self.scope.write_text(json.dumps({"schema": 1, "candidate": ["guide"], "context": ["a"]}))
        self.assertEqual({x["path"] for x in self.cli(*args, code=2)["changes"]}, {"a", "guide"})

    def git(self, *args):
        result = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def test_ignored_untracked_input_is_not_read_but_staged_input_is_checked(self):
        self.git("init")
        (self.root / ".gitignore").write_text("a\n")
        self.cli("snapshot", "--root", self.root, "--scope", self.scope, code=2)
        self.git("add", "-f", "a")
        self.assertEqual(self.snapshot()["entries"][0]["type"], "file")

    def test_tracking_checks_use_literal_paths_not_git_pathspecs(self):
        self.git("init")
        (self.root / ".gitignore").write_text("*.secret\n")
        (self.root / "x.secret").write_text("tracked sample")
        (self.root / "[x].secret").write_text("synthetic ignored private input")
        self.git("add", "-f", "x.secret")
        self.scope.write_text(json.dumps({"schema": 1, "candidate": ["[x].secret"], "context": []}))
        self.cli("snapshot", "--root", self.root, "--scope", self.scope, code=2)

    def test_literal_git_magic_filename_can_be_staged_and_verified(self):
        self.git("init")
        (self.root / ".gitignore").write_text("*.secret\n")
        (self.root / ":(glob)*.secret").write_text("synthetic tracked input")
        self.scope.write_text(json.dumps({"schema": 1, "candidate": [":(glob)*.secret"], "context": []}))
        self.cli("snapshot", "--root", self.root, "--scope", self.scope, code=2)
        self.git("--literal-pathspecs", "add", "-f", "--", ":(glob)*.secret")
        self.assertEqual(self.snapshot()["entries"][0]["type"], "file")

    def test_git_environment_cannot_select_another_repository_for_evidence(self):
        self.git("init")
        (self.root / ".gitignore").write_text("a\n")
        other = self.directory / "foreign"
        other.mkdir()
        for args in (("init",), ("config", "user.name", "WF Test"),
                     ("config", "user.email", "wf@example.invalid")):
            subprocess.run(["git", "-C", str(other), *args], check=True, capture_output=True)
        (other / "a").write_text("different tracked input")
        subprocess.run(["git", "-C", str(other), "add", "a"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(other), "commit", "-m", "foreign"], check=True, capture_output=True)
        polluted = {**os.environ, "GIT_DIR": str(other / ".git")}
        self.cli("snapshot", "--root", self.root, "--scope", self.scope, code=2, env=polluted)
        self.git("config", "user.name", "WF Test")
        self.git("config", "user.email", "wf@example.invalid")
        self.git("add", "-f", "a")
        self.git("commit", "-m", "local")
        local_sha = self.git("rev-parse", "HEAD")
        foreign_sha = subprocess.run(["git", "-C", str(other), "rev-parse", "HEAD"],
                                     check=True, capture_output=True, text=True).stdout.strip()
        ref = self.git("symbolic-ref", "HEAD")
        subprocess.run(["git", "-C", str(other), "update-ref", ref, foreign_sha], check=True, capture_output=True)
        value, roots = self.journal()
        value["after"]["files"] = value["before"]["files"]
        for side, sha in (("before", foreign_sha), ("after", local_sha)):
            value[side]["refs"] = [{"root": "source", "ref": ref, "sha": sha}]
        journal = self.write("journal.json", value)
        result = self.cli("check-state", "--journal", journal, "--roots", roots,
                          "--task", "T1_one", "--owner", "invocation-1", env=polluted)
        self.assertEqual(result["status"], "after")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO requires POSIX")
    def test_backlog_observation_rejects_non_regular_files_without_blocking(self):
        value, roots = self.journal()
        os.mkfifo(self.root / "BACKLOG.md")
        for side, section in (("before", "Open"), ("after", "Done")):
            value[side]["backlog"] = [{"root": "source", "path": "BACKLOG.md", "id": 1,
                                       "section": section, "row": "| 1 | One |"}]
        self.state(value, roots, code=2)

    def test_ignored_backlog_observation_is_not_read(self):
        value, roots = self.journal()
        self.git("init")
        (self.root / ".gitignore").write_text("secret-backlog\n")
        (self.root / "secret-backlog").write_text("## Open\n| 1 | One |\n## Done\n")
        for side, section, row in (("before", "Open", "| 1 | One |"),
                                   ("after", "Done", "| 1 | One |")):
            value[side]["backlog"] = [{"root": "source", "path": "secret-backlog", "id": 1,
                                       "section": section, "row": row}]
        self.state(value, roots, code=2)

    def test_broken_git_metadata_does_not_disable_ignore_protection(self):
        self.git("init")
        (self.root / ".gitignore").write_text("a\n")
        args = ("snapshot", "--root", self.root, "--scope", self.scope)
        self.cli(*args, code=2)
        (self.root / ".git/config").write_text("[malformed\n")
        self.cli(*args, code=2)

    def test_git_tracking_inspection_errors_do_not_count_as_untracked(self):
        self.git("init")
        self.assertEqual(self.snapshot()["entries"][0]["type"], "file")
        (self.root / ".git/index").write_bytes(b"broken index")
        self.cli("snapshot", "--root", self.root, "--scope", self.scope, code=2)

    def test_missing_ref_is_observed_as_null_in_valid_repository(self):
        self.git("init")
        self.git("config", "user.email", "wf@example.invalid")
        self.git("config", "user.name", "WF Test")
        self.git("add", "a")
        self.git("commit", "-m", "base")
        head = self.git("rev-parse", "HEAD")
        value, roots = self.journal()
        for side, sha in (("before", None), ("after", head)):
            value[side]["refs"] = [{"root": "source", "ref": "refs/heads/new", "sha": sha}]
        self.assertEqual(self.state(value, roots)["status"], "before")
        self.git("branch", "new", head)
        (self.root / "a").write_bytes(b"after")
        self.assertEqual(self.state(value, roots)["status"], "after")

    def journal(self):
        before = self.snapshot()["entries"][0].copy()
        before.pop("path")
        before.pop("role")
        after = {**before, "sha256": hashlib.sha256(b"after").hexdigest()}
        roots = {"source": str(self.root)}
        value = {"schema": 1, "task": "T1_one", "owner": "invocation-1",
                 "operation": "reconcile-code", "roots": roots,
                 "before": {"files": [{"root": "source", "path": "a", "entry": before}], "refs": [], "backlog": []},
                 "after": {"files": [{"root": "source", "path": "a", "entry": after}], "refs": [], "backlog": []}}
        return value, self.write("roots.json", roots)

    def state(self, value, roots, task="T1_one", code=0):
        journal = self.write("journal.json", value)
        return self.cli("check-state", "--journal", journal, "--task", task,
                        "--owner", "invocation-1", "--roots", roots, code=code)

    def test_recovery_before_after_and_conflict_never_mutates(self):
        value, roots = self.journal()
        self.assertEqual(self.state(value, roots)["status"], "before")
        (self.root / "a").write_bytes(b"after")
        self.assertEqual(self.state(value, roots)["status"], "after")
        (self.root / "a").write_bytes(b"user edit")
        self.assertEqual(self.state(value, roots, code=2)["status"], "conflict")
        self.assertEqual((self.root / "a").read_bytes(), b"user edit")

    def test_recovery_identity_missing_proof_and_partial_operation_fail_closed(self):
        value, roots = self.journal()
        self.state(value, roots, task="T2_other", code=2)
        self.write("roots.json", {"source": str(self.directory)})
        self.state(value, roots, code=2)
        self.write("roots.json", value["roots"])
        value["after"]["files"].append({"root": "source", "path": "other", "entry": {"type": "missing"}})
        self.state(value, roots, code=2)
        value["before"]["files"].append({"root": "source", "path": "other", "entry": {"type": "missing"}})
        (self.root / "other").write_text("unexpected")
        self.assertEqual(self.state(value, roots, code=2)["status"], "conflict")
        value["schema"] = 2
        self.state(value, roots, code=2)

    def test_recovery_does_not_read_ignored_source_or_accept_empty_proof(self):
        value, roots = self.journal()
        self.git("init")
        (self.root / ".gitignore").write_text("a\n")
        self.state(value, roots, code=2)
        for side in ("before", "after"):
            value[side] = {"files": [], "refs": [], "backlog": []}
        self.state(value, roots, code=2)

    def test_directory_move_observation_uses_identity_without_reading_contents(self):
        value, roots = self.journal()
        active, archive = self.root / "active", self.root / "archive"
        active.mkdir()
        (active / "private-note").write_text("not a recovery input")
        info = active.stat()
        identity = {"type": "directory", "mode": info.st_mode & 0o7777,
                    "device": info.st_dev, "inode": info.st_ino}
        for side, old, new in (("before", identity, {"type": "missing"}),
                               ("after", {"type": "missing"}, identity)):
            value[side]["files"] = [{"root": "source", "path": "active", "entry": old},
                                    {"root": "source", "path": "archive", "entry": new}]
        self.assertEqual(self.state(value, roots)["status"], "before")
        active.rename(archive)
        self.assertEqual(self.state(value, roots)["status"], "after")

    def test_backlog_row_scope_preserves_unrelated_rows_and_detects_duplicates(self):
        value, roots = self.journal()
        backlog = self.root / "BACKLOG.md"
        row = "| 1 | in-progress | One |"
        done = "| 1 | One | one |"
        backlog.write_text("## Open\n" + row + "\n| 2 | unrelated |\n## Done\n")
        for side, section, content in (("before", "Open", row), ("after", "Done", done)):
            value[side]["backlog"] = [{"root": "source", "path": "BACKLOG.md", "id": 1,
                                        "section": section, "row": content}]
        self.assertEqual(self.state(value, roots)["status"], "before")
        backlog.write_text("## Open\n| 1 | changed by user |\n## Done\n")
        self.assertEqual(self.state(value, roots, code=2)["status"], "conflict")
        backlog.write_text("## Open\n" + row + "\n| 2 | changed independently |\n## Done\n")
        self.assertEqual(self.state(value, roots)["status"], "before")
        backlog.write_text("## Open\n| 2 | changed independently |\n## Done\n" + done + "\n")
        (self.root / "a").write_bytes(b"after")
        self.assertEqual(self.state(value, roots)["status"], "after")
        backlog.write_text(backlog.read_text() + done + "\n")
        self.state(value, roots, code=2)

    def test_ref_state_is_read_only_and_requires_exact_observed_sha(self):
        self.git("init")
        self.git("config", "user.email", "wf@example.invalid")
        self.git("config", "user.name", "WF Test")
        self.git("add", "a")
        self.git("commit", "-m", "base")
        head = self.git("rev-parse", "HEAD")
        branch = self.git("symbolic-ref", "HEAD")
        value, roots = self.journal()
        for side in ("before", "after"):
            value[side]["refs"] = [{"root": "source", "ref": branch, "sha": head}]
        self.assertEqual(self.state(value, roots)["status"], "before")
        value["before"]["refs"][0]["sha"] = "0" * 40
        value["after"]["refs"][0]["sha"] = "0" * 40
        self.state(value, roots, code=2)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)


if __name__ == "__main__":
    unittest.main()
