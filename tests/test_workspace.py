"""Public CLI checks against real disposable Git repositories."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "wf_workspace.py"


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        # macOS /var is a symlink; use its canonical path for control paths.
        self.hub = Path(self.temp.name).resolve() / "repo"
        self.hub.mkdir()
        self.git("init")
        self.git("symbolic-ref", "HEAD", "refs/heads/develop")
        self.git("config", "user.name", "WF Test")
        self.git("config", "user.email", "wf@example.invalid")
        (self.hub / "shared.txt").write_text("base\n")
        (self.hub / "docs").mkdir()
        (self.hub / "docs" / "BACKLOG.md").write_text("# Backlog\n")
        self.git("add", ".")
        self.git("commit", "-m", "base")
        self.cli("init", "--hub", self.hub, "--target", "develop")

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args, cwd=None):
        result = subprocess.run(["git", "-C", str(cwd or self.hub), *map(str, args)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def worktrees(self):
        return [line for line in self.git("worktree", "list", "--porcelain").splitlines()
                if line.startswith(("worktree ", "branch "))]

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)],
                                capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        return result.stderr

    def start(self, task):
        return self.cli("start", "--hub", self.hub, "--task", task, "--target", "develop")

    def start_current(self, task="L_edit", *args, ok=True):
        return self.cli("start", "--hub", self.hub, "--task", task, "--target", "develop",
                        "--in-place", "--owner", "owner", "--path", "shared.txt", *args, ok=ok)

    def current(self, action, *args, task="L_edit", owner="owner", ok=True):
        return self.cli("current", action, "--hub", self.hub, "--task", task,
                        "--owner", owner, *args, ok=ok)

    def finish_current(self, task, result):
        archive = self.hub / ".wf" / "archive" / task
        archive.mkdir(parents=True)
        self.cli("finish", "--hub", self.hub, "--task", task, "--owner", "owner", "--commit", result)
        self.current("release", task=task)

    def test_new_isolated_worktrees_use_config_and_resume_keeps_saved_path(self):
        legacy = self.start("T1_one")
        self.assertEqual(Path(legacy["worktree"]), self.hub / ".git/wf/worktrees/T1_one")
        external_root = self.hub.parent / "external worktrees"
        self.git("config", "--local", "wf.worktreeRoot", external_root)
        external = self.start("T2_two")
        destination = external_root / "T2_two" / self.hub.name
        self.assertEqual(Path(external["worktree"]), destination)
        self.assertEqual(self.cli("status", "--project", destination)["task"], "T2_two")
        self.assertEqual(self.start("T1_one"), legacy)

        self.git("config", "--local", "wf.worktreeRoot", self.hub.parent / "next")
        self.assertEqual(self.start("T2_two"), external)
        self.assertEqual(self.cli("status", "--project", self.hub, "--all")["errors"], {})
        self.assertEqual(Path(self.start("T3_three")["worktree"]),
                         self.hub.parent / "next" / "T3_three" / self.hub.name)
        self.assertEqual(self.start_current()["worktree"], str(self.hub))

    def closed_squash(self, task="L_retire", integrate=True):
        record = self.start(task)
        source = Path(record["worktree"])
        (source / "shared.txt").write_text("task change\n")
        self.git("add", "shared.txt", cwd=source)
        self.git("commit", "-m", "source", cwd=source)
        source_head = self.git("rev-parse", "HEAD", cwd=source)
        (self.hub / "unrelated.txt").write_text("target change\n")
        self.git("add", "unrelated.txt")
        self.git("commit", "-m", "target advance")
        if integrate:
            self.git("cherry-pick", "--no-commit", source_head)
            self.git("commit", "-m", "squashed result")
        result = self.git("rev-parse", "HEAD")
        self.cli("lock", "--hub", self.hub, "--resource", "task-" + task, "--owner", "owner")
        (self.hub / ".wf/archive" / task).mkdir(parents=True)
        self.cli("finish", "--hub", self.hub, "--task", task, "--owner", "owner", "--commit", result)
        self.cli("unlock", "--hub", self.hub, "--resource", "task-" + task, "--owner", "owner")
        return source, source_head, result

    def retire(self, task="L_retire", *args, ok=True):
        return self.cli("retire", "--hub", self.hub, "--task", task, *args, ok=ok)

    def test_retire_squashed_task_preserves_history_and_active_binding(self):
        source, head, result = self.closed_squash()
        active = self.start("L_active")
        registry = self.hub / ".git/wf/state.json"
        before = registry.read_bytes()
        (self.hub / "later.txt").write_text("later change\n")
        self.git("add", "later.txt")
        self.git("commit", "-m", "later integration")
        checked = self.retire("L_retire", "--check")
        self.assertEqual(checked["result_commit"], result)
        self.assertEqual(registry.read_bytes(), before)
        self.assertTrue(source.exists())
        retired = self.retire()
        self.assertEqual(retired["retirement"]["phase"], "retired")
        self.assertFalse(source.exists())
        self.assertEqual(self.git("rev-parse", "wf/L_retire"), head)
        self.assertTrue((self.hub / ".wf/archive/L_retire").is_dir())
        all_tasks = self.cli("status", "--project", self.hub, "--all")
        self.assertEqual(all_tasks["errors"], {})
        self.assertEqual(all_tasks["tasks"]["L_active"], active)
        self.assertEqual(all_tasks["tasks"]["L_retire"]["result_commit"], result)
        self.assertEqual(self.retire(), retired)
        self.assertIn("already closed", self.cli("start", "--hub", self.hub,
                         "--target", "develop", "--task", "L_retire", ok=False))

    def test_retire_blocks_open_owned_dirty_and_unknown_files(self):
        active = self.start("L_open")
        self.assertIn("closed", self.retire("L_open", ok=False))
        self.assertTrue(Path(active["worktree"]).exists())
        source, _, _ = self.closed_squash()
        self.cli("lock", "--hub", self.hub, "--resource", "task-L_retire", "--owner", "other")
        self.assertIn("owned", self.retire(ok=False))
        self.cli("unlock", "--hub", self.hub, "--resource", "task-L_retire", "--owner", "other")
        (source / "shared.txt").write_text("unpublished edit\n")
        self.assertIn("clean", self.retire(ok=False))
        self.assertEqual((source / "shared.txt").read_text(), "unpublished edit\n")
        self.git("restore", "shared.txt", cwd=source)
        (source / "unique.txt").write_text("unknown\n")
        self.assertIn("clean", self.retire(ok=False))
        self.assertTrue((source / "unique.txt").exists())
        (source / "unique.txt").unlink()
        (self.hub / ".git/info/exclude").write_text("unique.txt\n")
        (source / "unique.txt").write_text("ignored but unknown\n")
        self.assertIn("clean", self.retire(ok=False))
        self.assertTrue(source.exists())

    def test_retire_rejects_closed_but_unintegrated_source(self):
        source, _, _ = self.closed_squash(integrate=False)
        self.assertIn("integrat", self.retire(ok=False))
        self.assertTrue(source.exists())
        self.assertNotIn("retirement", self.cli("status", "--project", self.hub, "--task", "L_retire"))

    def test_retire_rejects_current_missing_archive_and_locked_worktree(self):
        self.start_current()
        self.assertIn("closed isolated", self.retire("L_edit", ok=False))
        self.current("release")
        source, _, _ = self.closed_squash()
        archive = self.hub / ".wf/archive/L_retire"
        archive.rmdir()
        self.assertIn("archive", self.retire(ok=False))
        archive.mkdir()
        self.git("worktree", "lock", source)
        self.assertIn("locked", self.retire(ok=False))
        self.git("worktree", "unlock", source)
        self.assertTrue(source.exists())

    def test_retire_rejects_changed_prepared_source_and_reappearing_path(self):
        source, head, result = self.closed_squash()
        registry = self.hub / ".git/wf/state.json"
        state = json.loads(registry.read_text())
        state["tasks"]["L_retire"]["retirement"] = {
            "phase": "prepared", "source_commit": head, "result_commit": result}
        registry.write_text(json.dumps(state))
        self.git("commit", "--allow-empty", "-m", "different source commit", cwd=source)
        self.assertIn("source changed", self.retire(ok=False))
        self.git("reset", "--hard", head, cwd=source)
        self.retire()
        source.mkdir()
        (source / "user.txt").write_text("keep\n")
        self.assertIn("L_retire", self.cli("status", "--project", self.hub, "--all")["errors"])
        self.assertIn("reappeared", self.retire(ok=False))
        self.assertEqual((source / "user.txt").read_text(), "keep\n")

    def test_retire_missing_worktree_is_not_silently_accepted(self):
        source, _, _ = self.closed_squash()
        self.git("worktree", "remove", source)
        self.assertIn("L_retire", self.cli("status", "--project", self.hub, "--all")["errors"])
        self.retire(ok=False)
        self.assertIn("L_retire", self.cli("status", "--project", self.hub, "--all")["errors"])

    def test_retire_resumes_exact_prepared_record_after_git_removal(self):
        source, head, result = self.closed_squash()
        registry = self.hub / ".git/wf/state.json"
        state = json.loads(registry.read_text())
        state["tasks"]["L_retire"]["retirement"] = {
            "phase": "prepared", "source_commit": head, "result_commit": result}
        registry.write_text(json.dumps(state))
        self.git("worktree", "remove", source)
        self.assertIn("L_retire", self.cli("status", "--project", self.hub, "--all")["errors"])
        retired = self.retire()
        self.assertEqual(retired["retirement"]["phase"], "retired")
        self.assertEqual(self.cli("status", "--project", self.hub, "--all")["errors"], {})

    def test_external_worktree_rejects_unsafe_or_occupied_destination(self):
        registry = self.hub / ".git/wf/state.json"
        before = registry.read_bytes()
        external_root = self.hub.parent / "external"
        destination = external_root / "T1_one" / self.hub.name
        destination.mkdir(parents=True)
        (destination / "user.txt").write_text("preserve\n")
        symlink = self.hub.parent / "alias"
        symlink.symlink_to(external_root, target_is_directory=True)
        for root, message in (("", "absolute path"), ("relative", "absolute path"),
                              (self.hub / "nested", "outside the hub"),
                              (symlink, "symlink control path"),
                              (external_root, "destination already exists")):
            with self.subTest(root=root):
                self.git("config", "--local", "wf.worktreeRoot", root)
                self.assertIn(message, self.cli("start", "--hub", self.hub, "--task", "T1_one",
                                                "--target", "develop", ok=False))
                self.assertEqual(registry.read_bytes(), before)
        self.assertEqual((destination / "user.txt").read_text(), "preserve\n")

    def test_resume_rejects_incompatible_checkout_at_saved_external_path(self):
        self.git("config", "--local", "wf.worktreeRoot", self.hub.parent / "external")
        record = self.start("T1_one")
        destination = Path(record["worktree"])
        self.git("checkout", "-b", "wrong", cwd=destination)
        args = ("status", "--project", self.hub, "--task", "T1_one")
        self.assertIn("branch does not match", self.cli(*args, ok=False))
        self.git("checkout", "wf/T1_one", cwd=destination)

        moved = self.hub.parent / "moved"
        self.git("worktree", "move", destination, moved)
        destination.mkdir()
        (destination / ".git").write_bytes((moved / ".git").read_bytes())
        self.assertIn("not registered at the saved path", self.cli(*args, ok=False))
        (destination / ".git").unlink()
        self.git("clone", str(self.hub), str(destination))
        self.git("checkout", "-b", "wf/T1_one", cwd=destination)
        self.assertIn("repository identity changed", self.cli(*args, ok=False))

    def test_explicit_isolated_target_and_guarded_retarget(self):
        first = self.start("L_first")
        old = first["base"]
        self.git("branch", "wf/seo")
        status = Path(first["worktree"]) / ".wf/artifacts/L_first/STATUS.md"
        status.parent.mkdir(parents=True)
        status.write_text("Phase: discovery\nImplementation started: no\n")
        args = ("retarget", "--hub", self.hub, "--task", "L_first", "--owner", "one",
                "--expected-target", "develop", "--target", "wf/seo")
        self.assertIn("ownership", self.cli(*args, ok=False))
        self.cli("lock", "--hub", self.hub, "--resource", "task-L_first", "--owner", "one")
        changed = self.cli(*args)
        self.assertEqual((changed["target"], changed["base"], changed["worktree"]), ("wf/seo", old, first["worktree"]))
        self.assertIn("target changed", self.cli(*args, ok=False))
        self.cli("unlock", "--hub", self.hub, "--resource", "task-L_first", "--owner", "one")
        second = self.cli("start", "--hub", self.hub, "--task", "L_second", "--target", "wf/seo")
        self.assertEqual(second["target"], "wf/seo")
        default = self.start("L_default")
        self.assertEqual(default["target"], "develop")
        self.assertEqual(self.cli("status", "--project", self.hub, "--all")["errors"], {})
        new = self.git("commit-tree", self.git("rev-parse", f"{old}^{{tree}}"), "-p", old, "-m", "SEO")
        self.git("update-ref", "refs/heads/wf/seo", new, old)
        queue = ("--hub", self.hub, "--task", "L_first", "--owner", "one")
        ticket = self.cli("queue", "enqueue", *queue)["ticket"]
        self.assertEqual(self.cli("queue", "acquire", *queue, "--ticket", ticket)["target_head"], new)
        status.replace(status.parent.parent / "retained-status.md")
        status.parent.rmdir()
        (self.hub / ".wf/archive/L_first").mkdir(parents=True)
        result = self.cli("finish", *queue, "--commit", new)
        self.assertEqual(result["result_commit"], new)
        self.assertEqual(self.git("rev-parse", "develop"), old)

    def test_light_standalone_commits_in_place_and_preserves_index_and_other_work(self):
        worktrees = self.worktrees()
        self.assertEqual(self.start_current()["branch"], "develop")
        self.assertEqual(self.cli("status", "--project", self.hub)["task"], "L_edit")
        unrelated = self.hub / "unrelated"
        unrelated.write_text("staged")
        self.git("add", "unrelated")
        unrelated.write_text("working")
        source = self.hub / "shared.txt"
        source.write_text("adjusted")
        candidate = self.current("candidate")
        result = self.current("publish", "--tree", candidate["tree"], "--message", "Adjust text")
        self.assertEqual(self.git("rev-parse", "HEAD"), result["commit"])
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "unrelated")
        self.assertEqual(self.git("show", ":unrelated"), "staged")
        self.assertEqual(unrelated.read_text(), "working")
        self.assertEqual(self.git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"), "shared.txt")
        self.assertEqual(self.worktrees(), worktrees)
        self.finish_current("L_edit", result["commit"])
        self.assertEqual(self.start_current("L_next")["location"], "current")

    def test_current_candidate_batches_literal_missing_paths(self):
        nested = self.hub / "nested"
        nested.mkdir()
        for name in ("gone [1].txt", "keep.txt"):
            (nested / name).write_text(name)
        self.git("add", "nested")
        self.git("commit", "-m", "Add nested inputs")
        self.start_current("L_edit", "--path", "nested/gone [1].txt",
                           "--path", "nested/*.txt", "--path", ":absent")
        (self.hub / "shared.txt").unlink()
        (nested / "gone [1].txt").unlink()
        index = self.hub / ".git" / "index"
        before = index.read_bytes()
        result = self.current("candidate")
        self.assertCountEqual(result["paths"], ["nested/gone [1].txt", "shared.txt"])
        self.assertEqual(self.git("ls-tree", "-r", "--name-only", result["tree"]),
                         "docs/BACKLOG.md\nnested/keep.txt")
        self.assertEqual(index.read_bytes(), before)

    def test_light_local_backlog_commits_only_the_checked_projection(self):
        worktrees = self.worktrees()
        task = "T1_text"
        self.assertEqual(self.start_current(task, "--backlog-id", "1")["source"], 1)
        live = self.hub / "docs" / "BACKLOG.md"
        live.write_text("row 1 in progress\nother working row\n")
        projected = self.hub.parent / "projection"
        projected.write_text("row 1 done\n")
        (self.hub / "shared.txt").write_text("adjusted")
        candidate = self.current("candidate", "--backlog-file", projected, task=task)
        result = self.current("publish", "--backlog-file", projected, "--tree", candidate["tree"],
                              "--message", "Adjust text", task=task)
        self.assertEqual(self.git("show", "HEAD:docs/BACKLOG.md"), "row 1 done")
        backlog = self.cli("backlog", "read", "--hub", self.hub)
        self.assertEqual(backlog["text"], "row 1 in progress\nother working row\n")
        projected.write_text("row 1 done\nother working row\n")
        self.cli("backlog", "write", "--hub", self.hub, "--expected", backlog["sha256"], "--input", projected)
        self.finish_current(task, result["commit"])
        self.assertEqual(live.read_text(), "row 1 done\nother working row\n")
        self.assertEqual(self.worktrees(), worktrees)

    def test_current_start_blocks_other_branch_dirty_paths_and_context(self):
        self.git("switch", "-c", "other")
        self.assertIn("target branch", self.start_current(ok=False))
        self.git("switch", "develop")
        source = self.hub / "shared.txt"
        source.write_text("user work")
        self.assertIn("shared.txt", self.start_current(ok=False))
        source.write_text("base\n")
        context = self.hub / "docs" / "BACKLOG.md"
        context.write_text("modified check input")
        self.assertIn("check input", self.start_current("L_edit", "--context", "docs/BACKLOG.md", ok=False))
        self.assertEqual(self.cli("status", "--project", self.hub)["tasks"], {})

    def test_current_reservation_serializes_across_handoffs_and_preserves_isolated_runs(self):
        old = self.start("T1_full")
        self.start_current()
        self.assertIn("already owned", self.current("claim", owner="other", ok=False))
        self.current("release")
        self.assertIn("reserved", self.start_current("L_next", ok=False))
        self.assertIn("reserved", self.cli("lock", "--hub", self.hub, "--owner", "other",
                                          "--resource", "integration", ok=False))
        ticket = self.cli("queue", "enqueue", "--hub", self.hub, "--task", "T1_full", "--owner", "other")
        queued = self.cli("queue", "acquire", "--hub", self.hub, "--task", "T1_full",
                          "--owner", "other", "--ticket", ticket["ticket"])
        self.assertEqual(queued["status"], "waiting")
        self.assertEqual(self.current("claim", owner="resumed")["location"], "current")
        self.assertEqual(self.start("T1_full"), old)

    def test_concurrent_current_starts_reserve_only_one_task(self):
        args = [sys.executable, str(SCRIPT), "start", "--hub", str(self.hub), "--target",
                "develop", "--in-place", "--path", "shared.txt"]
        jobs = [subprocess.Popen([*args, "--task", "L_" + owner, "--owner", owner],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                for owner in ("first", "second")]
        for job in jobs:
            job.communicate(timeout=10)
        self.assertEqual(sorted(job.returncode for job in jobs), [0, 2])
        state = self.cli("status", "--project", self.hub, "--all")
        self.assertEqual(len(state["tasks"]), 1)
        self.assertEqual(len(self.worktrees()), 2)

    def test_publish_rejects_changed_checked_tree_and_head(self):
        self.start_current()
        source = self.hub / "shared.txt"
        source.write_text("checked")
        candidate = self.current("candidate")
        publish = ("publish", "--tree", candidate["tree"], "--message", "Adjust text")
        source.write_text("later change")
        self.assertIn("checked tree", self.current(*publish, ok=False))
        self.assertEqual(self.git("rev-parse", "HEAD"), candidate["base"])
        self.git("commit", "--allow-empty", "-m", "Concurrent update")
        self.assertIn("HEAD changed", self.current(*publish, ok=False))
        self.assertEqual(source.read_text(), "later change")

    def test_current_recovers_the_same_commit_after_index_lock(self):
        self.start_current()
        (self.hub / "shared.txt").write_text("checked")
        candidate = self.current("candidate")
        publish = ("publish", "--tree", candidate["tree"], "--message", "Adjust text")
        lock = self.hub / ".git" / "index.lock"
        lock.touch()
        self.assertIn("index.lock", self.current(*publish, ok=False))
        commit = self.git("rev-parse", "HEAD")
        self.assertNotEqual(commit, candidate["base"])
        lock.unlink()
        self.assertEqual(self.current(*publish)["commit"], commit)
        self.assertEqual(self.current(*publish)["commit"], commit)
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), "2")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_dependencies_reject_shared_worktree_paths(self):
        worktree = Path(self.start("T1_dependencies")["worktree"])
        modules = worktree / "apps" / "api" / "node_modules"
        modules.parent.mkdir(parents=True)
        shared = self.hub / "node_modules"
        (shared / ".bin").mkdir(parents=True)
        (shared / ".pnpm").mkdir()
        self.cli("dependencies", "--project", modules.parent)

        modules.symlink_to(shared, target_is_directory=True)
        error = self.cli("dependencies", "--project", worktree, ok=False)
        self.assertIn(str(modules), error)
        self.assertIn(str(shared), error)
        modules.unlink()
        modules.mkdir()

        for name in (".bin", ".pnpm"):
            with self.subTest(name=name):
                path = modules / name
                target = shared / name
                path.symlink_to(target, target_is_directory=True)
                error = self.cli("dependencies", "--project", worktree, ok=False)
                self.assertIn(str(path), error)
                self.assertIn(str(target), error)
                path.unlink()
                path.mkdir()

        self.cli("dependencies", "--project", worktree)

    def test_two_tasks_isolate_files_and_indexes(self):
        first = Path(self.start("T1_one")["worktree"])
        second = Path(self.start("T2_two")["worktree"])
        (first / "shared.txt").write_text("one\n")
        self.git("add", "shared.txt", cwd=first)
        (second / "shared.txt").write_text("two\n")
        self.assertEqual((self.hub / "shared.txt").read_text(), "base\n")
        self.assertEqual(self.git("diff", "--cached", "--name-only", cwd=first), "shared.txt")
        self.assertEqual(self.git("diff", "--cached", "--name-only", cwd=second), "")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")
        self.assertIn("multiple active", self.cli("status", "--project", self.hub, ok=False))
        self.assertEqual(self.cli("status", "--project", first)["task"], "T1_one")
        self.cli("status", "--project", first, "--task", "T2_two", ok=False)
        self.assertEqual(self.cli("status", "--project", self.hub, "--task", "T2_two")["task"], "T2_two")

    def test_init_and_resume_are_idempotent(self):
        self.cli("init", "--hub", self.hub, "--target", "develop")
        initial = self.start("T1_one")
        self.assertEqual(self.start("T1_one"), initial)
        self.assertEqual(self.cli("status", "--project", self.hub)["base"], initial["base"])
        self.git("switch", "-c", "other")
        self.cli("init", "--hub", self.hub, "--target", "other", ok=False)

    def test_persistent_ownership_rejects_takeover_and_wrong_release(self):
        common = ("--hub", self.hub, "--resource", "T1_one")
        self.cli("lock", *common, "--owner", "first")
        self.cli("lock", *common, "--owner", "second", ok=False)
        self.cli("lock", *common, "--owner", "first", ok=False)
        self.cli("unlock", *common, "--owner", "second", ok=False)
        self.cli("unlock", *common, "--owner", "first")
        self.cli("lock", *common, "--owner", "second")

    def test_backlog_compare_and_swap_preserves_winner(self):
        snapshot = self.cli("backlog", "read", "--hub", self.hub)
        update = self.hub.parent / "update.md"
        update.write_text("# Winner\n")
        self.cli("backlog", "write", "--hub", self.hub, "--expected", snapshot["sha256"], "--input", update)
        update.write_text("# Loser\n")
        self.cli("backlog", "write", "--hub", self.hub, "--expected", snapshot["sha256"], "--input", update, ok=False)
        self.assertEqual((self.hub / "docs/BACKLOG.md").read_text(), "# Winner\n")
        self.assertEqual(self.cli("backlog", "read", "--hub", self.hub)["sha256"], hashlib.sha256(b"# Winner\n").hexdigest())

    def test_generated_github_overview_cannot_be_used_as_canonical_backlog(self):
        backlog = self.hub / "docs/BACKLOG.md"
        original = backlog.read_bytes()
        snapshot = self.cli("backlog", "read", "--hub", self.hub)
        update = self.hub.parent / "update.md"
        update.write_text("must not replace the generated view\n")
        for binding in (False, True):
            with self.subTest(binding=binding):
                if binding:
                    (self.hub / ".wf-tracker.json").write_text(
                        json.dumps({"schema": 1, "backend": "github", "repository": "example/project"}))
                    backlog.write_bytes(original)
                else:
                    backlog.write_text("<!-- wf-github-overview: 1 -->\n# Cached view\n")
                before = backlog.read_bytes()
                self.assertIn("GitHub Issues", self.cli("backlog", "read", "--hub", self.hub, ok=False))
                self.assertIn("GitHub Issues", self.cli("backlog", "write", "--hub", self.hub,
                    "--expected", snapshot["sha256"], "--input", update, ok=False))
                self.assertEqual(backlog.read_bytes(), before)

    def test_github_workspace_binds_issue_identity_and_blocks_pending_migration(self):
        config = self.hub / ".wf-tracker.json"
        config.write_text(json.dumps({"schema": 1, "backend": "github", "repository": "example/project"}))
        external_root = self.hub.parent / "external"
        self.git("config", "--local", "wf.worktreeRoot", external_root)
        self.git("branch", "wf/seo")
        self.assertIn("exact issue", self.start_error("T1_one"))
        args = ("start", "--hub", self.hub, "--task", "T1_one", "--target", "wf/seo",
                "--issue-repository", "example/project", "--issue-number", "1")
        record = self.cli(*args)
        self.assertEqual(record["tracker"], {"backend": "github", "repository": "example/project", "number": 1})
        self.assertEqual(record["target"], "wf/seo")
        self.assertEqual(Path(record["worktree"]), external_root / "T1_one" / self.hub.name)
        self.assertIn("identity", self.cli(*args[:-3], "different/project", "--issue-number", "1", ok=False))
        journal = self.hub / ".wf/operations/tracker-migration.json"
        journal.parent.mkdir(parents=True)
        journal.write_text(json.dumps({"phase": "creating"}))
        self.assertIn("migration pending", self.cli(*args, ok=False))
        journal.write_text(json.dumps({"phase": "complete"}))
        self.assertEqual(self.cli(*args)["tracker"], record["tracker"])

    def test_control_and_backlog_symlinks_are_rejected(self):
        registry = self.hub / ".git/wf/state.json"
        outside = self.hub.parent / "outside.json"
        outside.write_bytes(registry.read_bytes())
        registry.unlink()
        registry.symlink_to(outside)
        self.cli("status", "--project", self.hub, ok=False)
        registry.unlink()
        registry.write_bytes(outside.read_bytes())
        backlog = self.hub / "docs/BACKLOG.md"
        outside_md = self.hub.parent / "outside.md"
        outside_md.write_text("untouched\n")
        backlog.unlink()
        backlog.symlink_to(outside_md)
        self.cli("backlog", "read", "--hub", self.hub, ok=False)
        self.assertEqual(outside_md.read_text(), "untouched\n")

    def test_task_input_and_foreign_checkout_are_rejected(self):
        self.cli("start", "--hub", self.hub, "--task", "../escape", "--target", "develop", ok=False)
        record = self.start("T1_one")
        self.cli("start", "--hub", record["worktree"], "--task", "T2_two", "--target", "develop", ok=False)
        self.git("worktree", "add", "-b", "unregistered", str(self.hub.parent / "foreign"))
        self.cli("status", "--project", self.hub.parent / "foreign", ok=False)

    def test_existing_user_branch_and_partial_start_are_preserved(self):
        self.git("branch", "wf/T1_one")
        self.start_error("T1_one")
        self.assertEqual(self.git("rev-parse", "wf/T1_one"), self.git("rev-parse", "HEAD"))
        path = self.hub / ".git/wf/state.json"
        state = json.loads(path.read_text())
        state["tasks"]["T2_two"] = {"state": "preparing", "worktree": str(self.hub / ".git/wf/worktrees/T2_two"), "branch": "wf/T2_two", "target": "develop", "base": self.git("rev-parse", "HEAD")}
        path.write_text(json.dumps(state))
        self.assertIn("interrupted", self.start_error("T2_two"))

    def start_error(self, task):
        return self.cli("start", "--hub", self.hub, "--task", task, "--target", "develop", ok=False)

    def test_concurrent_ownership_has_one_winner(self):
        processes = [subprocess.Popen(
            [sys.executable, str(SCRIPT), "lock", "--hub", str(self.hub),
             "--resource", "T1_one", "--owner", token],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            for token in ("one", "two")]
        codes = []
        for process in processes:
            output, error = process.communicate(timeout=10)
            self.assertNotIn("Traceback", error)
            codes.append(process.returncode)
        self.assertEqual(sorted(codes), [0, 2])

    def queue(self, action, task="T1_one", owner="one", ticket=None, ok=True):
        args = ["queue", action, "--hub", self.hub, "--task", task, "--owner", owner]
        if ticket is not None:
            args += ["--ticket", ticket]
        return self.cli(*args, ok=ok)

    def edit_queue(self, edit):
        path = self.hub / ".git/wf/state.json"
        state = json.loads(path.read_text())
        edit(state)
        path.write_text(json.dumps(state))

    def test_queue_fifo_duplicate_and_atomic_acquire(self):
        for task in ("T1_one", "T2_two", "T3_three"):
            self.start(task)
        first = self.queue("enqueue")
        self.assertEqual(self.queue("enqueue")["ticket"], first["ticket"])
        second = self.queue("enqueue", "T2_two", "two")
        third = self.queue("enqueue", "T3_three", "three")
        self.assertEqual([first["position"], second["position"], third["position"]], [1, 2, 3])
        self.assertIn("queued", self.queue("enqueue", owner="other", ok=False))
        self.assertIn("queue", self.cli("lock", "--hub", self.hub, "--resource", "integration", "--owner", "bypass", ok=False))
        self.assertEqual(self.queue("acquire", "T2_two", "two", second["ticket"])["status"], "waiting")
        self.cli("lock", "--hub", self.hub, "--resource", "task-T1_one", "--owner", "editor")
        self.assertEqual(self.queue("acquire", ticket=first["ticket"])["status"], "waiting")
        state = json.loads((self.hub / ".git/wf/state.json").read_text())
        self.assertNotIn("integration", state["owners"])
        self.cli("unlock", "--hub", self.hub, "--resource", "task-T1_one", "--owner", "editor")
        self.assertEqual(self.queue("acquire", ticket=first["ticket"])["status"], "acquired")
        self.assertEqual(self.queue("acquire", ticket=first["ticket"])["status"], "acquired")
        self.assertEqual(self.queue("acquire", "T2_two", "two", second["ticket"])["status"], "waiting")
        for task, owner, ticket in (("T1_one", "one", first["ticket"]), ("T2_two", "two", second["ticket"]), ("T3_three", "three", third["ticket"])):
            if owner != "one":
                self.assertEqual(self.queue("acquire", task, owner, ticket)["status"], "acquired")
            for resource in ("integration", "task-" + task):
                self.cli("unlock", "--hub", self.hub, "--resource", resource, "--owner", owner)

    def test_queue_expiry_renewal_cancel_and_active_lock_preservation(self):
        self.start("T1_one")
        self.start("T2_two")
        first = self.queue("enqueue")
        second = self.queue("enqueue", "T2_two", "two")
        self.assertIn("owner", self.queue("cancel", owner="foreign", ticket=first["ticket"], ok=False))
        def shorten(state):
            state["integration_queue"]["entries"][1]["expires_at"] -= 60
        self.edit_queue(shorten)
        renewed = self.queue("acquire", "T2_two", "two", second["ticket"])
        self.assertEqual(renewed["deadline"], second["deadline"])
        self.assertGreater(renewed["expires_at"], second["expires_at"] - 10)
        self.assertEqual(renewed["status"], "waiting")
        def expire(state):
            state["integration_queue"]["entries"][0]["expires_at"] = state["integration_queue"]["entries"][0]["created_at"]
        self.edit_queue(expire)
        self.assertEqual(self.queue("acquire", ticket=first["ticket"])["status"], "expired")
        self.assertEqual(self.queue("acquire", "T2_two", "two", second["ticket"])["status"], "acquired")
        self.assertEqual(self.queue("cancel", "T2_two", "two", second["ticket"])["status"], "acquired")
        self.assertIn("owned", self.cli("lock", "--hub", self.hub, "--resource", "integration", "--owner", "other", ok=False))

    def test_queue_timeout_and_status_are_read_only(self):
        self.start("T1_one")
        first = self.queue("enqueue")
        def timeout(state):
            entry = state["integration_queue"]["entries"][0]
            for field in ("created_at", "expires_at", "deadline"):
                entry[field] -= 901
        self.edit_queue(timeout)
        path = self.hub / ".git/wf/state.json"
        before = path.read_bytes()
        self.assertEqual(self.queue("status")["entries"], [])
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.queue("acquire", ticket=first["ticket"])["status"], "expired")
        new = self.queue("enqueue", owner="new")
        self.assertGreater(new["ticket"], first["ticket"])
        self.assertEqual(self.queue("cancel", owner="new", ticket=new["ticket"])["status"], "cancelled")
        self.assertEqual(self.queue("cancel", owner="new", ticket=new["ticket"])["status"], "absent")

    def test_queue_renewal_never_extends_original_deadline(self):
        import time
        self.start("T1_one")
        self.cli("lock", "--hub", self.hub, "--resource", "integration", "--owner", "busy")
        first = self.queue("enqueue")
        def near_deadline(state):
            entry = state["integration_queue"]["entries"][0]
            entry.update(created_at=time.time() - 890, deadline=time.time() + 9,
                         expires_at=time.time() + 5)
        self.edit_queue(near_deadline)
        renewed = self.queue("acquire", ticket=first["ticket"])
        self.assertEqual(renewed["status"], "waiting")
        self.assertEqual(renewed["expires_at"], renewed["deadline"])
        self.assertEqual(self.queue("enqueue")["deadline"], renewed["deadline"])

    def test_queue_revalidates_binding_and_returns_current_target(self):
        self.start("T1_one")
        first = self.queue("enqueue")
        (self.hub / "shared.txt").write_text("new target\n")
        self.git("add", "shared.txt")
        self.git("commit", "-m", "target advanced")
        acquired = self.queue("acquire", ticket=first["ticket"])
        self.assertEqual(acquired["target_head"], self.git("rev-parse", "HEAD"))
        for resource in ("integration", "task-T1_one"):
            self.cli("unlock", "--hub", self.hub, "--resource", resource, "--owner", "one")
        second = self.queue("enqueue", owner="two")
        worktree = self.hub / ".git/wf/worktrees/T1_one"
        self.git("switch", "-c", "tampered", cwd=worktree)
        self.assertIn("branch", self.queue("acquire", owner="two", ticket=second["ticket"], ok=False))
        self.assertNotIn("integration", json.loads((self.hub / ".git/wf/state.json").read_text())["owners"])

    def test_queue_malformed_state_fails_closed(self):
        self.start("T1_one")
        self.queue("enqueue")
        path = self.hub / ".git/wf/state.json"
        original = path.read_bytes()
        for invalid in ([], {"next_ticket": 1, "entries": "bad"}, {"next_ticket": True, "entries": []}):
            state = json.loads(original)
            state["integration_queue"] = invalid
            path.write_text(json.dumps(state))
            before = path.read_bytes()
            self.queue("status", ok=False)
            self.assertEqual(path.read_bytes(), before)
        path.write_bytes(original)

    def test_queue_concurrent_enqueue_and_acquire_have_one_fifo_winner(self):
        tasks = ("T1_one", "T2_two", "T3_three")
        for task in tasks:
            self.start(task)
        def processes(action, requests):
            jobs = []
            for task, owner, ticket in requests:
                args = [sys.executable, str(SCRIPT), "queue", action, "--hub", str(self.hub),
                        "--task", task, "--owner", owner]
                if ticket is not None:
                    args += ["--ticket", str(ticket)]
                jobs.append(subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True))
            results = []
            for job in jobs:
                output, error = job.communicate(timeout=10)
                self.assertEqual(job.returncode, 0, error)
                results.append(json.loads(output))
            return results
        queued = processes("enqueue", [(task, task, None) for task in tasks])
        self.assertEqual(sorted(entry["ticket"] for entry in queued), [1, 2, 3])
        replies = processes("acquire", [(e["task"], e["owner"], e["ticket"]) for e in queued])
        winners = [entry for entry in replies if entry["status"] == "acquired"]
        self.assertEqual(len(winners), 1)
        self.assertEqual(winners[0]["ticket"], 1)
        owners = json.loads((self.hub / ".git/wf/state.json").read_text())["owners"]
        self.assertEqual(owners, {"integration": winners[0]["owner"],
                                  "task-" + winners[0]["task"]: winners[0]["owner"]})

    def test_short_control_contention_waits_then_succeeds(self):
        import fcntl
        import time
        with (self.hub / ".git/wf/guard").open("rb") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            process = subprocess.Popen([sys.executable, str(SCRIPT), "status", "--project", str(self.hub), "--all"],
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            time.sleep(0.2)
            self.assertIsNone(process.poll())
            fcntl.flock(guard, fcntl.LOCK_UN)
            output, error = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 0, error)
        self.assertEqual(json.loads(output)["tasks"], {})

    def test_dirty_hub_inputs_are_not_copied_or_changed(self):
        (self.hub / "shared.txt").write_text("user work\n")
        (self.hub / "local-secret").write_text("not an input\n")
        record = self.start("T1_one")
        worktree = Path(record["worktree"])
        self.assertEqual((worktree / "shared.txt").read_text(), "base\n")
        self.assertFalse((worktree / "local-secret").exists())
        self.assertEqual((self.hub / "shared.txt").read_text(), "user work\n")

    def test_list_and_finish_keep_worktree_but_exclude_closed_from_selection(self):
        first = self.start("T1_one")
        self.start("T2_two")
        self.assertEqual(set(self.cli("status", "--project", self.hub, "--all")["tasks"]), {"T1_one", "T2_two"})
        owner = ("--hub", self.hub, "--resource", "task-T1_one", "--owner", "coordinator")
        self.cli("lock", *owner)
        commit = self.git("rev-parse", "HEAD")
        finish = ("finish", "--hub", self.hub, "--task", "T1_one", "--owner", "coordinator", "--commit", commit)
        self.cli(*finish, ok=False)
        archive = self.hub / ".wf/archive/T1_one"
        archive.mkdir(parents=True)
        self.cli("finish", "--hub", self.hub, "--task", "T1_one", "--owner", "wrong", "--commit", commit, ok=False)
        closed = self.cli(*finish)
        self.assertEqual(closed["lifecycle"], "closed")
        self.assertEqual(closed["result_commit"], commit)
        self.assertTrue(Path(first["worktree"]).is_dir())
        self.assertEqual(self.cli("status", "--project", self.hub)["task"], "T2_two")
        self.assertEqual(self.cli("status", "--project", self.hub, "--task", "T1_one")["lifecycle"], "closed")
        self.cli("unlock", *owner)
        self.start_error("T1_one")

    def test_complete_resumes_after_finish_and_releases_only_owned_locks(self):
        self.start("T1_one")
        self.start("T2_two")
        for resource in ("task-T1_one", "integration"):
            self.cli("lock", "--hub", self.hub, "--resource", resource, "--owner", "first")
        commit = self.git("rev-parse", "HEAD")
        archive = self.hub / ".wf/archive/T1_one"
        archive.mkdir(parents=True)
        journal = self.hub / ".wf/closeout/T1_one.md"
        journal.parent.mkdir(parents=True)
        journal.write_text("confirmed completed closeout\n")
        integration = self.hub / ".wf/integrations/T1_one.md"
        integration.parent.mkdir(parents=True)
        integration.write_text("completed integration\n")
        proof = {"schema": 1, "task": "T1_one", "owner": "first", "commit": commit,
                 "phase": "complete", "journal_sha256": hashlib.sha256(journal.read_bytes()).hexdigest(),
                 "integration_sha256": hashlib.sha256(integration.read_bytes()).hexdigest(),
                 "archive_device": archive.stat().st_dev, "archive_inode": archive.stat().st_ino}
        confirmation = journal.with_name("T1_one.confirmed.json")
        args = ("--hub", self.hub, "--task", "T1_one", "--owner", "first", "--commit", commit)
        self.cli("complete", *args, ok=False)
        confirmation.write_text(json.dumps(proof))
        self.cli("unlock", "--hub", self.hub, "--resource", "integration", "--owner", "first")
        self.cli("lock", "--hub", self.hub, "--resource", "integration", "--owner", "second")
        self.cli("complete", *args, ok=False)
        self.cli("unlock", "--hub", self.hub, "--resource", "integration", "--owner", "first", ok=False)
        self.cli("unlock", "--hub", self.hub, "--resource", "integration", "--owner", "second")
        self.cli("lock", "--hub", self.hub, "--resource", "integration", "--owner", "first")
        self.cli("finish", *args)
        hook = self.hub / "scripts/wf-codegraph.py"
        hook.parent.mkdir()
        hook.write_text("import pathlib, sys\npathlib.Path('hook-result').write_text(sys.argv[1])\nsys.exit(1)\n")
        self.cli("complete", "--hub", self.hub, "--task", "T1_one", "--owner", "wrong", "--commit", commit, ok=False)
        confirmation.write_text(json.dumps({**proof, "phase": "prepared"}))
        self.cli("complete", *args, ok=False)
        confirmation.write_text(json.dumps(proof))
        integration.write_text("unfinished integration")
        self.cli("complete", *args, ok=False)
        self.cli("lock", "--hub", self.hub, "--resource", "integration", "--owner", "second", ok=False)
        integration.write_text("completed integration\n")
        self.cli("complete", *args)
        self.assertEqual(self.git("rev-parse", "HEAD"), commit)
        self.assertEqual((self.hub / "hook-result").read_text(), commit)
        self.cli("lock", "--hub", self.hub, "--resource", "integration", "--owner", "second")
        self.cli("lock", "--hub", self.hub, "--resource", "task-T2_two", "--owner", "second")
        self.cli("complete", *args)
        self.cli("unlock", "--hub", self.hub, "--resource", "integration", "--owner", "first", ok=False)
        hook.unlink()
        next_archive = self.hub / ".wf/archive/T2_two"
        next_archive.mkdir()
        next_journal = self.hub / ".wf/closeout/T2_two.md"
        next_journal.write_text("completed")
        next_integration = self.hub / ".wf/integrations/T2_two.md"
        next_integration.write_text("completed")
        next_journal.with_name("T2_two.confirmed.json").write_text(json.dumps({
            "schema": 1, "task": "T2_two", "owner": "second", "commit": commit,
            "phase": "complete", "journal_sha256": hashlib.sha256(next_journal.read_bytes()).hexdigest(),
            "integration_sha256": hashlib.sha256(next_integration.read_bytes()).hexdigest(),
            "archive_device": next_archive.stat().st_dev, "archive_inode": next_archive.stat().st_ino}))
        self.cli("complete", "--hub", self.hub, "--task", "T2_two", "--owner", "second", "--commit", commit)

    def test_completion_serializes_lock_release_with_hook(self):
        self.start("T1_one")
        for resource in ("task-T1_one", "integration"):
            self.cli("lock", "--hub", self.hub, "--resource", resource, "--owner", "first")
        commit = self.git("rev-parse", "HEAD")
        archive = self.hub / ".wf/archive/T1_one"
        archive.mkdir(parents=True)
        journal = self.hub / ".wf/closeout/T1_one.md"
        journal.parent.mkdir(parents=True)
        journal.write_text("completed")
        integration = self.hub / ".wf/integrations/T1_one.md"
        integration.parent.mkdir(parents=True)
        integration.write_text("completed")
        journal.with_name("T1_one.confirmed.json").write_text(json.dumps({
            "schema": 1, "task": "T1_one", "owner": "first", "commit": commit,
            "phase": "complete", "journal_sha256": hashlib.sha256(journal.read_bytes()).hexdigest(),
            "integration_sha256": hashlib.sha256(integration.read_bytes()).hexdigest(),
            "archive_device": archive.stat().st_dev, "archive_inode": archive.stat().st_ino}))
        hook = self.hub / "scripts/wf-codegraph.py"
        hook.parent.mkdir()
        hook.write_text("import pathlib, time\np=pathlib.Path('.')\n(p/'started').touch()\n"
                        "while not (p/'continue').exists(): time.sleep(.01)\n")
        command = [sys.executable, str(SCRIPT), "complete", "--hub", str(self.hub),
                   "--task", "T1_one", "--owner", "first", "--commit", commit]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 10
            while not (self.hub / "started").exists() and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue((self.hub / "started").exists())
            competitor = subprocess.Popen([sys.executable, str(SCRIPT), "unlock", "--hub", str(self.hub),
                                           "--resource", "integration", "--owner", "first"],
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            time.sleep(.1)
            self.assertIsNone(competitor.poll())
            (self.hub / "continue").touch()
            self.assertEqual(process.wait(timeout=10), 0)
            self.assertEqual(competitor.wait(timeout=10), 2)
        finally:
            (self.hub / "continue").touch()
            process.communicate(timeout=10)
            if 'competitor' in locals():
                competitor.communicate(timeout=10)

    def test_malformed_registry_and_tampered_binding_fail_closed(self):
        self.start("T1_one")
        path = self.hub / ".git/wf/state.json"
        original = json.loads(path.read_text())
        for malformed in ([], {"schema": 1}, {**original, "tasks": []}):
            path.write_text(json.dumps(malformed))
            self.assertNotIn("Traceback", self.cli("status", "--project", self.hub, ok=False))
        for field, value in (("branch", "develop"), ("target", "other"), ("base", "abc")):
            state = json.loads(json.dumps(original))
            state["tasks"]["T1_one"][field] = value
            path.write_text(json.dumps(state))
            self.cli("status", "--project", self.hub, "--task", "T1_one", ok=False)

    def test_shared_state_busy_fails_without_waiting(self):
        import fcntl
        with (self.hub / ".git/wf/guard").open("r+") as guard:
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertIn("busy", self.cli("backlog", "read", "--hub", self.hub, ok=False))

    def test_all_status_preserves_healthy_tasks_when_another_start_is_interrupted(self):
        healthy = self.start("T1_one")
        path = self.hub / ".git/wf/state.json"
        state = json.loads(path.read_text())
        state["tasks"]["T2_two"] = {**healthy, "state": "preparing", "branch": "wf/T2_two",
                                   "worktree": str(self.hub / ".git/wf/worktrees/T2_two")}
        path.write_text(json.dumps(state))
        before = path.read_bytes()
        result = self.cli("status", "--project", self.hub, "--all")
        self.assertEqual(result["tasks"], {"T1_one": healthy})
        self.assertIn("interrupted", result["errors"]["T2_two"])
        self.assertEqual(path.read_bytes(), before)
        self.cli("status", "--project", self.hub, "--task", "T2_two", ok=False)
        self.assertEqual(self.cli("status", "--project", self.hub, "--task", "T1_one")["task"], "T1_one")
        state["tasks"]["T3_invalid"] = []
        path.write_text(json.dumps(state))
        result = self.cli("status", "--project", self.hub, "--all")
        self.assertEqual(set(result["tasks"]), {"T1_one"})
        self.assertEqual(set(result["errors"]), {"T2_two", "T3_invalid"})
        self.assertEqual(self.cli("status", "--project", self.hub, "--task", "T1_one")["task"], "T1_one")
        self.cli("status", "--project", self.hub, "--task", "T3_invalid", ok=False)

    def test_preflight_accepts_existing_checkout_without_initializing_wf(self):
        project = self.hub.parent / "legacy"
        self.git("clone", "--no-hardlinks", str(self.hub), str(project))
        (project / "user.txt").write_text("preserve untracked work\n")
        before = {str(p.relative_to(project)): p.read_bytes() for p in project.rglob("*") if p.is_file()}
        result = self.cli("preflight", "--project", project)
        self.assertEqual(result, {"project": str(project), "head": self.git("rev-parse", "HEAD", cwd=project)})
        after = {str(p.relative_to(project)): p.read_bytes() for p in project.rglob("*") if p.is_file()}
        self.assertEqual(after, before)
        self.assertFalse((project / ".git/wf").exists())
        self.assertFalse((project / ".wf").exists())

    def test_preflight_refuses_plain_empty_and_bare_repositories_without_writes(self):
        plain = self.hub.parent / "plain"
        plain.mkdir()
        (plain / "user.txt").write_text("preserve\n")
        self.assertIn("Git working tree", self.cli("preflight", "--project", plain, ok=False))
        self.assertEqual({p.name for p in plain.iterdir()}, {"user.txt"})
        self.git("init", str(plain))
        self.assertIn("HEAD commit", self.cli("preflight", "--project", plain, ok=False))
        self.assertFalse((plain / ".git/wf").exists())
        self.assertFalse((plain / ".wf").exists())
        bare = self.hub.parent / "bare.git"
        self.git("clone", "--bare", str(self.hub), str(bare))
        self.assertIn("Git working tree", self.cli("preflight", "--project", bare, ok=False))

    def test_preflight_accepts_linked_and_detached_worktrees(self):
        worktree = self.hub.parent / "candidate"
        self.git("worktree", "add", "--detach", str(worktree))
        result = self.cli("preflight", "--project", worktree)
        self.assertEqual(result["project"], str(worktree))
        self.assertEqual(result["head"], self.git("rev-parse", "HEAD"))
        self.assertFalse((worktree / ".wf").exists())

    def test_preflight_blocks_broken_git_metadata_and_ignores_foreign_git_selectors(self):
        plain = self.hub.parent / "plain"
        plain.mkdir()
        result = subprocess.run([sys.executable, str(SCRIPT), "preflight", "--project", str(plain)],
                                env={**os.environ, "GIT_DIR": str(self.hub / ".git"), "GIT_WORK_TREE": str(self.hub)},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("Git working tree", result.stderr)
        config = self.hub / ".git/config"
        config.write_text("[malformed\n")
        self.assertIn("Git working tree", self.cli("preflight", "--project", self.hub, ok=False))
        self.assertEqual(config.read_text(), "[malformed\n")

    def test_preflight_does_not_require_posix_locking(self):
        script = "import runpy,sys; sys.modules['fcntl']=None; sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0],run_name='__main__')"
        result = subprocess.run([sys.executable, "-c", script, str(SCRIPT), "preflight", "--project", str(self.hub)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads(result.stdout)["project"], str(self.hub))
        project = self.hub.parent / "no-posix"
        self.git("clone", "--no-hardlinks", str(self.hub), str(project))
        result = subprocess.run([sys.executable, "-c", script, str(SCRIPT), "init", "--hub", str(project),
                                 "--target", "develop"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("POSIX", result.stderr)
        self.assertFalse((project / ".git/wf").exists())

    def test_preflight_missing_git_executable_does_not_create_project_state(self):
        project = self.hub.parent / "no-git"
        project.mkdir()
        (project / "user.txt").write_text("preserve\n")
        result = subprocess.run([sys.executable, str(SCRIPT), "preflight", "--project", str(project)],
                                env={**os.environ, "PATH": str(project)}, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("WF requires Git", result.stderr)
        self.assertEqual({p.name for p in project.iterdir()}, {"user.txt"})

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root bypasses file mode restrictions")
    def test_state_reads_work_without_write_permission(self):
        control = self.hub / ".git/wf"
        guard, state = control / "guard", control / "state.json"
        paths = (control, guard, state)
        modes = [p.stat().st_mode & 0o777 for p in paths]
        before = (guard.read_bytes(), state.read_bytes(), guard.stat().st_ino, guard.stat().st_mtime_ns,
                  {p.name for p in control.iterdir()})
        try:
            control.chmod(0o500)
            guard.chmod(0o400)
            state.chmod(0o400)
            self.assertEqual(self.cli("status", "--project", self.hub, "--all")["tasks"], {})
            self.assertEqual(self.cli("backlog", "read", "--hub", self.hub)["text"], "# Backlog\n")
            self.cli("lock", "--hub", self.hub, "--resource", "task-T1_one", "--owner", "writer", ok=False)
            after = (guard.read_bytes(), state.read_bytes(), guard.stat().st_ino, guard.stat().st_mtime_ns,
                     {p.name for p in control.iterdir()})
            self.assertEqual(before, after)
        finally:
            for path, mode in zip(paths, modes):
                path.chmod(mode)

    def test_shared_readers_coexist_and_exclude_state_and_backlog_writers(self):
        import fcntl
        control = self.hub / ".git/wf"
        state = (control / "state.json").read_bytes()
        backlog = (self.hub / "docs/BACKLOG.md").read_bytes()
        snapshot = self.cli("backlog", "read", "--hub", self.hub)
        update = self.hub.parent / "update.md"
        update.write_text("# Must not be written\n")
        with (control / "guard").open("rb") as reader:
            fcntl.flock(reader, fcntl.LOCK_SH | fcntl.LOCK_NB)
            self.cli("status", "--project", self.hub, "--all")
            self.cli("backlog", "read", "--hub", self.hub)
            self.assertIn("busy", self.cli("lock", "--hub", self.hub, "--resource", "task-T1_one",
                                            "--owner", "writer", ok=False))
            self.assertIn("busy", self.cli("backlog", "write", "--hub", self.hub,
                                            "--expected", snapshot["sha256"], "--input", update, ok=False))
        self.assertEqual((control / "state.json").read_bytes(), state)
        self.assertEqual((self.hub / "docs/BACKLOG.md").read_bytes(), backlog)
        self.cli("lock", "--hub", self.hub, "--resource", "task-T1_one", "--owner", "writer")
        self.cli("backlog", "write", "--hub", self.hub, "--expected", snapshot["sha256"], "--input", update)

    def test_exclusive_writer_blocks_status_and_backlog_readers(self):
        import fcntl
        with (self.hub / ".git/wf/guard").open("rb") as writer:
            fcntl.flock(writer, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertIn("busy", self.cli("status", "--project", self.hub, "--all", ok=False))
            self.assertIn("busy", self.cli("backlog", "read", "--hub", self.hub, ok=False))

    def test_read_commands_do_not_recreate_missing_guard(self):
        control = self.hub / ".git/wf"
        state = (control / "state.json").read_bytes()
        (control / "guard").unlink()
        self.assertIn("guard", self.cli("status", "--project", self.hub, "--all", ok=False))
        self.assertFalse((control / "guard").exists())
        self.assertIn("guard", self.cli("backlog", "read", "--hub", self.hub, ok=False))
        self.assertFalse((control / "guard").exists())
        self.assertEqual((control / "state.json").read_bytes(), state)


if __name__ == "__main__":
    unittest.main()
