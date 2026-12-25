#!/usr/bin/env python3
"""Local WF worktree bindings, exclusive ownership and backlog compare-and-swap."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

BACKLOG_PATH = "docs/BACKLOG.md"


class Blocked(Exception):
    pass


def safe_path(value):
    path = Path(os.path.abspath(value))
    for ancestor in (path, *path.parents):
        if ancestor.is_symlink():
            raise Blocked(f"symlink control path: {ancestor}")
    return path


def key(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}", value):
        raise Blocked("expected a single safe task/resource component")
    return value


def git(project, *args, index=None, missing_ok=False):
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    result = subprocess.run(["git", "--literal-pathspecs", "-C", str(project), *args],
                            text=True, capture_output=True, env=env)
    if missing_ok and result.returncode == 1 and not result.stderr:
        return None
    if result.returncode:
        raise Blocked(result.stderr.strip() or f"git failed: {' '.join(args)}")
    return result.stdout.rstrip("\n") if "-z" in args else result.stdout.strip()


def checkout(project):
    project = safe_path(project)
    return safe_path(git(project, "rev-parse", "--show-toplevel"))


def preflight(args):
    project = safe_path(args.project)
    try:
        if git(project, "rev-parse", "--is-inside-work-tree") != "true":
            raise Blocked("bare repository is not a working tree")
        project = checkout(project)
    except (Blocked, OSError) as error:
        raise Blocked(f"WF requires Git and a valid Git working tree; no project changes made. {error}") from error
    try:
        head = git(project, "rev-parse", "--verify", "HEAD^{commit}")
    except (Blocked, OSError) as error:
        raise Blocked("WF requires an existing HEAD commit; create the initial commit explicitly before retrying") from error
    return {"project": str(project), "head": head}


def dependencies(args):
    state = preflight(args)
    root = Path(state["project"])

    def fail_walk(error):
        raise error

    for folder, dirs, files in os.walk(root, onerror=fail_walk):
        if Path(folder) != root and (".git" in dirs or ".git" in files):
            dirs.clear()
            continue
        if ".git" in dirs:
            dirs.remove(".git")
        if "node_modules" not in dirs and "node_modules" not in files:
            continue
        if "node_modules" in dirs:
            dirs.remove("node_modules")
        modules = Path(folder) / "node_modules"
        for path in (modules, modules / ".bin", modules / ".pnpm"):
            if path != modules and not path.is_symlink() and not path.exists():
                continue
            try:
                target = path.resolve(strict=True)
            except (OSError, RuntimeError) as error:
                raise Blocked(f"cannot resolve dependency directory {path}: {error}") from error
            if not target.is_relative_to(root) or target == root:
                raise Blocked(f"dependency directory leaves worktree: {path} -> {target} (root: {root})")
            if not target.is_dir():
                raise Blocked(f"dependency path is not a directory: {path} -> {target}")
    return state


def control(project):
    project = checkout(project)
    common = git(project, "rev-parse", "--git-common-dir")
    common = safe_path(project / common)
    return project, safe_path(common / "wf")


def atomic_bytes(path, data, mode=0o600):
    safe_path(path)
    fd, temporary = tempfile.mkstemp(prefix=".wf-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(data)
            output.flush()
            os.fchmod(output.fileno(), mode)
            os.fsync(output.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def save(root, state):
    atomic_bytes(root / "state.json", (json.dumps(state, indent=2) + "\n").encode())


@contextmanager
def guard(root, create=False, *, read_only=False):
    try:
        import fcntl
    except ImportError as error:
        raise Blocked("POSIX file locking unavailable; registered workspace operations are unsupported") from error
    safe_path(root)
    if create and read_only:
        raise Blocked("read-only operation cannot initialize control state")
    if create:
        root.mkdir(exist_ok=True)
    guard_path = safe_path(root / "guard")
    if guard_path.exists() and not guard_path.is_file():
        raise Blocked("guard is not a regular file")
    flags = (os.O_RDONLY if read_only else os.O_CREAT | os.O_RDWR) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(guard_path, flags, 0o600)
    try:
        deadline = time.monotonic() + 5
        while True:
            try:
                mode = fcntl.LOCK_SH if read_only else fcntl.LOCK_EX
                fcntl.flock(fd, mode | fcntl.LOCK_NB)
                break
            except BlockingIOError as error:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise Blocked("shared state busy after 5 seconds; retry later") from error
                time.sleep(min(0.05, remaining))
        yield fd
    finally:
        os.close(fd)


def load(root):
    path = safe_path(root / "state.json")
    try:
        if not path.is_file():
            raise Blocked("registry is not a regular file")
        state = json.loads(path.read_text())
        if not isinstance(state, dict) or state.get("schema") != 1:
            raise Blocked("invalid registry schema")
        if not isinstance(state.get("tasks"), dict) or not isinstance(state.get("owners"), dict):
            raise Blocked("invalid registry task/owner mapping")
        if not isinstance(state.get("hub"), str) or not isinstance(state.get("target"), str):
            raise Blocked("invalid hub or target")
        if str(checkout(state["hub"])) != state["hub"]:
            raise Blocked("hub identity mismatch")
        _, actual = control(state["hub"])
        if actual != root:
            raise Blocked("foreign common Git directory")
        branch(state["hub"], state["target"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise Blocked("missing, invalid or foreign WF registry; preserve it") from error
    validate_queue(state)
    return state


def require_hub(project, state):
    if str(project) != state["hub"]:
        raise Blocked("this operation requires the registered hub checkout")


def branch(project, value):
    git(project, "check-ref-format", f"refs/heads/{value}")
    git(project, "rev-parse", "--verify", f"refs/heads/{value}^{{commit}}")
    return value


def isolated_worktree(root, task, external_root):
    if external_root is None:
        return safe_path(root / "worktrees" / task)
    hub = root.parent.parent
    path = Path(external_root)
    if not path.is_absolute() or ".." in path.parts:
        raise Blocked("wf.worktreeRoot must be an absolute path without '..'")
    destination = safe_path(path / task / hub.name)
    if destination.is_relative_to(hub) or hub.is_relative_to(destination):
        raise Blocked("external worktree destination must be outside the hub checkout")
    return destination


def worktree_entries(hub):
    return [entry.split("\0") for entry in
            git(hub, "worktree", "list", "--porcelain", "-z").split("\0\0") if entry]


def registered_path(hub, path):
    return any(entry[0] == f"worktree {path}" for entry in worktree_entries(hub))


def validate_binding(root, task, record, target, *, allow_pending=False):
    key(task)
    if not isinstance(record, dict):
        raise Blocked("invalid task binding")
    location = record.get("location", "isolated")
    if location not in ("current", "isolated"):
        raise Blocked("unknown task workspace location")
    current = location == "current"
    if "isolated_target" in record:
        if current or not isinstance(record["isolated_target"], str):
            raise Blocked("invalid isolated target")
        target = branch(root.parent, record["isolated_target"])
    if record.get("target") != target or record.get("branch") != (target if current else f"wf/{task}"):
        raise Blocked("task target or branch identity mismatch")
    if record.get("lifecycle", "open") not in ("open", "closed"):
        raise Blocked("invalid task lifecycle")
    tracker = record.get("tracker")
    if tracker is not None:
        if (not isinstance(tracker, dict) or set(tracker) != {"backend", "repository", "number"}
                or tracker["backend"] != "github" or type(tracker["number"]) is not int
                or tracker["number"] < 1 or not isinstance(tracker["repository"], str)
                or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", tracker["repository"])
                or not task.startswith(f"T{tracker['number']}_")):
            raise Blocked("invalid task tracker identity")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", record.get("base", "")):
        raise Blocked("invalid task base commit")
    git(root.parent, "rev-parse", "--verify", f"{record['base']}^{{commit}}")
    expected = (safe_path(root.parent.parent) if current else
                isolated_worktree(root, task, record.get("worktree_root")))
    if record.get("worktree") != str(expected):
        raise Blocked("task worktree does not match registry location")
    if record.get("state") != "active":
        raise Blocked("interrupted task start; preserve partial state and inspect before recovery")
    retirement = record.get("retirement")
    if retirement is not None:
        if (current or record.get("lifecycle") != "closed"
                or not isinstance(retirement, dict)
                or set(retirement) != {"phase", "source_commit", "result_commit"}
                or retirement["phase"] not in ("prepared", "retired")
                or retirement["result_commit"] != record.get("result_commit")
                or any(not isinstance(retirement[field], str)
                       or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", retirement[field])
                       for field in ("source_commit", "result_commit"))):
            raise Blocked("invalid retirement receipt")
        absent = not expected.exists() and not registered_path(root.parent.parent, expected)
        if retirement["phase"] == "retired":
            if not absent:
                raise Blocked("retired worktree path or Git registration reappeared; preserve it")
            return record
        if absent:
            if allow_pending:
                return record
            raise Blocked("retirement interrupted; rerun retire for this exact task")
    actual, actual_root = control(expected)
    if actual != expected or actual_root != root:
        raise Blocked("worktree repository identity changed")
    if not current:
        registered = git(expected, "worktree", "list", "--porcelain", "-z").split("\0\0")
        if not any(entry.startswith(f"worktree {expected}\0") for entry in registered):
            raise Blocked("worktree is not registered at the saved path")
    if (not current or record.get("lifecycle", "open") == "open") and (
        git(expected, "symbolic-ref", "--short", "HEAD") != record.get("branch")
    ):
        raise Blocked("worktree branch does not match task binding")
    if current:
        scoped_paths(record.get("paths"), record.get("context"))
        validate_source(task, record.get("source"), tracker)
        publication = record.get("publication")
        if publication is not None:
            fields = ("commit", "tree")
            if (not isinstance(publication, dict)
                    or any(not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", publication.get(field, ""))
                           for field in fields)
                    or not isinstance(publication.get("paths"), list)
                    or not set(publication["paths"]).issubset(
                        record["paths"] + ([BACKLOG_PATH] if type(record["source"]) is int else []))
                    or type(publication.get("reconciled")) is not bool):
                raise Blocked("invalid current publication journal")
    return record


def init(args):
    hub, root = control(args.hub)
    target = branch(hub, args.target)
    common = root.parent
    if safe_path(hub / ".git") != common or not (hub / ".git").is_dir():
        raise Blocked("hub must be the primary checkout")
    if git(hub, "symbolic-ref", "--short", "HEAD") != target:
        raise Blocked("hub must have the target branch checked out")
    with guard(root, create=True):
        if (root / "state.json").exists():
            state = load(root)
            if state["hub"] != str(hub) or state["target"] != target:
                raise Blocked("registry already belongs to a different hub or target")
        else:
            if any(p.name != "guard" for p in root.iterdir()):
                raise Blocked("unrecognized WF control contents; preserve them")
            state = {"schema": 1, "hub": str(hub), "target": target,
                     "tasks": {}, "owners": {}}
            save(root, state)
    return state


def status(args):
    project, root = control(args.project)
    with guard(root, read_only=True):
        state = load(root)
        if args.all:
            require_hub(project, state)
            tasks, errors = {}, {}
            for task, record in state["tasks"].items():
                try:
                    tasks[task] = validate_binding(root, task, record, state["target"])
                except (Blocked, OSError, ValueError, TypeError, AttributeError) as error:
                    errors[task] = str(error)
            return {"hub": state["hub"], "target": state["target"], "tasks": tasks,
                    "errors": errors}
        open_tasks = {task: record for task, record in state["tasks"].items()
                      if not isinstance(record, dict) or record.get("lifecycle", "open") != "closed"}
        matches = [task for task, record in state["tasks"].items()
                   if isinstance(record, dict) and record.get("worktree") == str(project)]
        if str(project) == state["hub"]:
            if args.task:
                selected = key(args.task)
            elif len(open_tasks) == 1:
                selected = next(iter(open_tasks))
            elif open_tasks:
                raise Blocked("multiple active tasks; specify --task at hub")
            else:
                return {"hub": state["hub"], "tasks": {}}
        else:
            if len(matches) != 1 or (args.task and args.task != matches[0]):
                raise Blocked("wrong or unregistered task worktree")
            selected = matches[0]
        if selected not in state["tasks"]:
            raise Blocked("unknown task")
        return {**validate_binding(root, selected, state["tasks"][selected], state["target"]),
                "task": selected, "hub": state["hub"]}


def issue_binding(args, hub):
    repository = getattr(args, "issue_repository", None)
    number = getattr(args, "issue_number", None)
    if bool(repository) != (number is not None):
        raise Blocked("issue repository and number must be supplied together")
    binding = safe_path(hub / ".wf-tracker.json")
    config = json.loads(binding.read_text()) if binding.exists() else {}
    if config and (not isinstance(config, dict) or config.get("schema") != 1
                   or config.get("backend") not in ("local", "github")):
        raise Blocked("invalid hub tracker binding")
    if config.get("backend") == "github" and repository is None and not (
        args.backlog_id is None and args.task.startswith("L_")
    ):
        raise Blocked("GitHub workspace requires exact issue repository and number")
    if repository is None:
        return None
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or number < 1:
        raise Blocked("invalid issue identity")
    if config.get("backend") != "github" or config.get("repository") != repository:
        raise Blocked("issue identity differs from the hub tracker binding")
    if not args.task.startswith(f"T{number}_"):
        raise Blocked("task key does not match issue number")
    return {"backend": "github", "repository": repository, "number": number}


def scoped_paths(paths, context):
    if not isinstance(paths, list) or not paths or not isinstance(context, list):
        raise Blocked("declare exact source paths and check inputs")
    for path in paths + context:
        if (not isinstance(path, str) or any(ord(char) < 32 for char in path)
                or any(part in ("", ".", "..", ".git") for part in path.split("/"))):
            raise Blocked("expected literal project-relative file paths")
    if any(path.split("/")[0] in (".wf", "graphify-out") or path == BACKLOG_PATH for path in paths):
        raise Blocked("operational files cannot be source paths")


def validate_source(task, source, tracker):
    if tracker and source == "github":
        return
    if not tracker and source == "none" and task.startswith("L_"):
        return
    if not tracker and type(source) is int and source > 0 and task.startswith(f"T{source}_"):
        return
    raise Blocked("current workspace requires an exact tracker identity or an L_ task key")


def overlaps(path, paths):
    return any(path == other or path.startswith(other + "/") or other.startswith(path + "/")
               for other in paths)


def current_changes(project, record, starting=False):
    paths = record["paths"]
    for path in paths + record["context"]:
        item = project / path
        safe_path(item.parent)
        if item.is_dir() and not item.is_symlink():
            raise Blocked(f"expected a source file: {path}")
    for line in git(project, "ls-files", "-v", "-z", "--", *paths, *record["context"]).split("\0"):
        if line and line[0] != "H":
            raise Blocked(f"unsupported index entry on source or check input: {line[2:]}")
    status = git(project, "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all", "--ignore-submodules=none")
    for line in filter(None, status.split("\0")):
        flags, path = line[:2], line[3:]
        if "U" in flags or flags in ("DD", "AA"):
            raise Blocked(f"unmerged index entry: {path}")
        if not overlaps(path, paths + record["context"]):
            continue
        if starting or path not in paths or flags[0] not in (" ", "?"):
            raise Blocked(f"working or staged change overlaps source or check input: {path}")


def require_current_head(project, record, allowed):
    if git(project, "symbolic-ref", "--short", "HEAD") != record["target"]:
        raise Blocked("current checkout must have the target branch checked out")
    for marker in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "sequencer"):
        path = project / git(project, "rev-parse", "--git-path", marker)
        if path.exists():
            raise Blocked("finish the existing Git operation before continuing")
    head = git(project, "rev-parse", "HEAD")
    if head not in allowed:
        raise Blocked("target HEAD changed; preserve the task and its evidence")
    return head


def active_current(state):
    return any(isinstance(r, dict) and r.get("location") == "current" and r.get("lifecycle") == "open"
               for r in state["tasks"].values())


def check_owner_token(owner):
    if not owner or len(owner) > 200:
        raise Blocked("owner must be a nonempty invocation token, at most 200 characters")


def claim_current(state, task, owner):
    check_owner_token(owner)
    resources = ("task-" + task, "integration")
    if any(state["owners"].get(name) not in (None, owner) for name in resources):
        raise Blocked("task or integration already owned; preserve existing ownership")
    state["owners"].update(dict.fromkeys(resources, owner))


def start(args):
    hub, root = control(args.hub)
    task = key(args.task)
    with guard(root):
        state = load(root)
        require_hub(hub, state)
        migration = safe_path(hub / ".wf/operations/tracker-migration.json")
        if migration.exists() and json.loads(migration.read_text()).get("phase") != "complete":
            raise Blocked("tracker migration pending; finish migration before starting tasks")
        tracker = issue_binding(args, hub)
        if args.backlog_id is not None and (tracker or not args.in_place):
            raise Blocked("explicit backlog identity applies only to a current local backlog task")
        target = branch(hub, args.target)
        if args.in_place and target != state["target"]:
            raise Blocked("current task target differs from registered target")
        if target != state["target"] and tracker is None and not task.startswith("L_"):
            raise Blocked("alternate target requires GitHub tracking or a standalone task")
        if task in state["tasks"]:
            if state["tasks"][task].get("tracker") != tracker:
                raise Blocked("task tracker identity mismatch")
            if state["tasks"][task].get("lifecycle") == "closed":
                raise Blocked("task is already closed; reopening requires a new task")
            record = validate_binding(root, task, state["tasks"][task], state["target"])
            if target != record["target"]:
                raise Blocked("task already has a different target; use guarded retarget before implementation")
            return record
        if args.in_place:
            source = "github" if tracker else args.backlog_id if args.backlog_id is not None else "none"
            validate_source(task, source, tracker)
            scoped_paths(args.path, args.context)
            if active_current(state) or live_queue(validate_queue(state), time.time()):
                raise Blocked("current checkout reserved or integration already queued")
            active = safe_path(hub / ".wf/artifacts")
            if active.exists() and any(active.iterdir()):
                raise Blocked("current checkout has existing WF artifacts; resolve their ownership first")
            record = {"worktree": str(hub), "branch": target, "target": target,
                      "base": git(hub, "rev-parse", "HEAD"), "state": "active",
                      "lifecycle": "open", "location": "current", "source": source,
                      "paths": sorted(set(args.path)), "context": sorted(set(args.context))}
            require_current_head(hub, record, [record["base"]])
            current_changes(hub, record, starting=True)
            if args.backlog_id is not None and git(
                hub, "diff", "--cached", "--name-only", "-z", record["base"], "--", BACKLOG_PATH
            ):
                raise Blocked("local backlog has staged changes")
            claim_current(state, task, args.owner)
            if tracker:
                record["tracker"] = tracker
            state["tasks"][task] = record
            save(root, state)
            return record
        configured = git(hub, "config", "--local", "-z", "--get", "wf.worktreeRoot", missing_ok=True)
        external_root = configured.removesuffix("\0") if configured is not None else None
        worktree = isolated_worktree(root, task, external_root)
        task_branch = f"wf/{task}"
        if any(target == item.get("branch") for item in state["tasks"].values() if item.get("location") != "current"):
            raise Blocked("cannot integrate into a WF task branch")
        if worktree.exists():
            raise Blocked("worktree destination already exists; preserve it")
        refs = git(hub, "for-each-ref", "--format=%(refname)", f"refs/heads/{task_branch}")
        if refs:
            raise Blocked("task branch already exists; preserve it")
        base = git(hub, "rev-parse", f"refs/heads/{target}^{{commit}}")
        record = {"worktree": str(worktree), "branch": task_branch,
                  "base": base, "target": target, "state": "preparing", "lifecycle": "open"}
        if external_root is not None:
            record["worktree_root"] = str(worktree.parent.parent)
        if target != state["target"]:
            record["isolated_target"] = target
        if tracker is not None:
            record["tracker"] = tracker
        elif task.startswith("L_"):
            record["source"] = "none"
        worktree.parent.mkdir(parents=True, exist_ok=True)
        state["tasks"][task] = record
        save(root, state)
        try:
            git(hub, "worktree", "add", "-b", task_branch, str(worktree), base)
            record["state"] = "active"
            save(root, state)
        except (Blocked, OSError) as error:
            raise Blocked(f"task start interrupted; registry and partial work preserved: {error}") from error
        return record


QUEUE_WAIT_SECONDS = 900
QUEUE_LEASE_SECONDS = 90


def validate_queue(state):
    queue = state.get("integration_queue", {"next_ticket": 1, "entries": []})
    if (not isinstance(queue, dict) or type(queue.get("next_ticket")) is not int
            or queue["next_ticket"] < 1 or not isinstance(queue.get("entries"), list)):
        raise Blocked("invalid integration queue; preserve registry")
    previous, tasks, owners = 0, set(), set()
    for entry in queue["entries"]:
        if not isinstance(entry, dict):
            raise Blocked("invalid integration queue entry")
        ticket, task, owner = entry.get("ticket"), entry.get("task"), entry.get("owner")
        if (type(ticket) is not int or not previous < ticket < queue["next_ticket"]
                or not isinstance(task, str) or task not in state["tasks"]
                or not isinstance(owner, str) or not 0 < len(owner) <= 200
                or task in tasks or owner in owners):
            raise Blocked("invalid integration queue identity/order")
        key(task)
        stamps = [entry.get(field) for field in ("created_at", "expires_at", "deadline")]
        if (any(type(v) not in (int, float) or not math.isfinite(v) for v in stamps)
                or not 0 <= stamps[0] <= stamps[1] <= stamps[2]
                or stamps[2] - stamps[0] > QUEUE_WAIT_SECONDS):
            raise Blocked("invalid integration queue timestamps")
        previous = ticket
        tasks.add(task)
        owners.add(owner)
    return queue


def live_queue(queue, now):
    return [entry for entry in queue["entries"]
            if now < entry["expires_at"] and now < entry["deadline"]]


def retarget(args):
    hub, root = control(args.hub)
    task = key(args.task)
    with guard(root):
        state = load(root)
        require_hub(hub, state)
        if state["owners"].get(f"task-{task}") != args.owner:
            raise Blocked("retarget requires task ownership")
        if "integration" in state["owners"] or live_queue(validate_queue(state), time.time()):
            raise Blocked("integration in progress or queued")
        record = validate_binding(root, task, state["tasks"][task], state["target"])
        if record.get("location") == "current" or record["lifecycle"] != "open":
            raise Blocked("only open isolated tasks can change target")
        if record["target"] != args.expected_target:
            raise Blocked("target changed; reread the task binding")
        paths = [
            safe_path(hub / ".wf" / folder / (task + ".md"))
            for folder in ("integrations", "closeout")
        ]
        if any(path.exists() for path in paths):
            raise Blocked("existing integration or closeout journal must be resolved first")
        source = Path(record["worktree"])
        status_path = safe_path(source / ".wf/artifacts" / task / "STATUS.md")
        status = status_path.read_text()
        if re.findall(r"^Phase: (.+)$", status, re.M) != ["discovery"] or re.findall(
            r"^Implementation started: (.+)$", status, re.M
        ) != ["no"]:
            raise Blocked("retarget requires recorded discovery before implementation")
        target = branch(hub, args.target)
        if target != state["target"] and record.get("tracker") is None and not task.startswith("L_"):
            raise Blocked("alternate target requires GitHub tracking or a standalone task")
        if any(target == item.get("branch") for item in state["tasks"].values() if item.get("location") != "current"):
            raise Blocked("cannot integrate into a WF task branch")
        git(hub, "merge-base", "--is-ancestor", record["base"], f"refs/heads/{target}")
        record["target"] = target
        if target == state["target"]:
            record.pop("isolated_target", None)
        else:
            record["isolated_target"] = target
        save(root, state)
        return record


def queue(args):
    project, root = control(args.hub)
    task = key(args.task)
    if not args.owner or len(args.owner) > 200:
        raise Blocked("owner must be a nonempty invocation token, at most 200 characters")
    if args.action in ("acquire", "cancel") and (args.ticket is None or args.ticket < 1):
        raise Blocked("acquire/cancel requires a positive --ticket")
    with guard(root, read_only=args.action == "status"):
        state = load(root)
        require_hub(project, state)
        if task not in state["tasks"]:
            raise Blocked("unknown queue task")
        record = validate_binding(root, task, state["tasks"][task], state["target"])
        if record.get("location") == "current":
            raise Blocked("current task already reserves the integration checkout; use current claim")
        if record.get("lifecycle", "open") != "open":
            raise Blocked("closed task cannot enter integration queue")
        queue = validate_queue(state)
        target_head = git(project, "rev-parse", f"refs/heads/{record['target']}") if args.action == "acquire" else None
        now = time.time()
        entries = live_queue(queue, now)
        if args.action == "status":
            return {"entries": [{**entry, "position": index + 1} for index, entry in enumerate(entries)],
                    "integration_owner": state["owners"].get("integration")}
        resource = "task-" + task
        owners = state["owners"]
        if owners.get("integration") == args.owner and owners.get(resource) == args.owner:
            return {"status": "acquired", "task": task, "target_head": git(project, "rev-parse", f"refs/heads/{record['target']}")}
        entry = next((e for e in queue["entries"] if e["task"] == task), None)
        if entry and entry["owner"] != args.owner and entry in entries:
            raise Blocked("task already queued by another owner")
        if args.action == "enqueue":
            if owners.get(resource) == args.owner:
                raise Blocked("release own task resource before queue waiting")
            if entry and entry["owner"] == args.owner and entry not in entries:
                return {"status": "expired", "ticket": entry["ticket"]}
            if entry not in entries:
                if any(e["owner"] == args.owner for e in entries):
                    raise Blocked("owner already queued for another task")
                entry = {"task": task, "owner": args.owner, "ticket": queue["next_ticket"],
                         "created_at": now, "expires_at": now + QUEUE_LEASE_SECONDS,
                         "deadline": now + QUEUE_WAIT_SECONDS}
                queue["next_ticket"] += 1
                entries.append(entry)
        else:
            requested = next((e for e in queue["entries"] if e["ticket"] == args.ticket), None)
            if requested and (requested["owner"] != args.owner or requested["task"] != task):
                raise Blocked("queue ticket owner/task mismatch")
            if requested is None or requested not in entries:
                queue["entries"] = entries
                state["integration_queue"] = queue
                save(root, state)
                return {"status": "absent" if args.action == "cancel" else "expired", "ticket": args.ticket}
            entry = requested
        if args.action == "cancel":
            entries.remove(entry)
            result = {"status": "cancelled", "ticket": entry["ticket"]}
        else:
            entry["expires_at"] = min(now + QUEUE_LEASE_SECONDS, entry["deadline"])
            position = entries.index(entry) + 1
            result = {**entry, "position": position, "status": "waiting"}
            if (args.action == "acquire" and position == 1 and not active_current(state)
                    and "integration" not in owners and resource not in owners):
                owners.update({"integration": args.owner, resource: args.owner})
                entries.remove(entry)
                result.update(status="acquired", target_head=target_head)
        queue["entries"] = entries
        state["integration_queue"] = queue
        save(root, state)
        return result


def ownership(args, release=False):
    project, root = control(args.hub)
    resource = key(args.resource)
    if not args.owner or len(args.owner) > 200:
        raise Blocked("owner must be a nonempty invocation token, at most 200 characters")
    with guard(root):
        state = load(root)
        require_hub(project, state)
        owners = state["owners"]
        if release:
            if owners.get(resource) != args.owner:
                raise Blocked("owner mismatch; lock preserved")
            del owners[resource]
        else:
            if resource in owners:
                raise Blocked("resource already owned; do not take over automatically")
            if resource == "integration":
                if active_current(state):
                    raise Blocked("current task has reserved the integration checkout")
                if live_queue(validate_queue(state), time.time()):
                    raise Blocked("integration queue has waiting requests; use queue acquire")
            owners[resource] = args.owner
        save(root, state)
    return {"resource": resource, "released": release}


def backlog(args):
    project, root = control(args.hub)
    with guard(root, read_only=args.action == "read"):
        state = load(root)
        require_hub(project, state)
        path = safe_path(project / "docs" / "BACKLOG.md")
        if path.exists() and not path.is_file():
            raise Blocked("backlog is not a regular file")
        old = path.read_bytes() if path.exists() else b""
        binding = safe_path(project / ".wf-tracker.json")
        github = binding.exists() and json.loads(binding.read_text()).get("backend") == "github"
        if github or b"<!-- wf-github-overview: 1 -->" in old:
            raise Blocked("GitHub Issues are canonical; use wf_tracker.py, not the local backlog writer")
        digest = hashlib.sha256(old).hexdigest()
        if args.action == "read":
            return {"sha256": digest, "text": old.decode("utf-8"), "exists": path.exists(),
                    "mode": path.stat().st_mode & 0o777 if path.exists() else None}
        if not args.expected or digest != args.expected:
            raise Blocked("backlog changed; reread and recompute the intended row update")
        if not args.input:
            raise Blocked("backlog write requires --input")
        data = safe_path(args.input).read_bytes()
        data.decode("utf-8")
        if not path.parent.is_dir():
            raise Blocked("docs directory missing; prepare it explicitly")
        mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
        atomic_bytes(path, data, mode)
        return {"before_sha256": digest, "sha256": hashlib.sha256(data).hexdigest(), "mode": mode}


def current_tree(project, record, folder, projection):
    index = folder / "candidate"
    git(project, "read-tree", record["base"], index=index)
    # Only add paths present in the base or working tree (including symlinks).
    missing = {p for p in record["paths"] if not os.path.lexists(project / p)}
    matched = set()
    if missing:
        tracked = git(project, "ls-files", "-z", "--", *sorted(missing), index=index)
        for path in tracked.split("\0"):
            # A literal Git pathspec can also match tracked descendants.
            while path:
                if path in missing:
                    matched.add(path)
                path = os.path.dirname(path)
    paths = [p for p in record["paths"] if p not in missing or p in matched]
    if paths:
        git(project, "add", "--all", "--", *paths, index=index)
    if projection:
        git(project, "update-index", "--add", "--cacheinfo",
            "100644", projection, BACKLOG_PATH, index=index)
    return git(project, "write-tree", index=index)


def reconcile_current(project, record, journal, folder):
    paths = journal["paths"]
    if not paths:
        return
    real_index = safe_path(project / git(project, "rev-parse", "--git-path", "index"))
    lock = safe_path(real_index.with_name(real_index.name + ".lock"))
    with lock.open("xb") as locked:
        replaced = False
        try:
            index = folder / "reconciled"
            if real_index.exists():
                shutil.copyfile(real_index, index)
                os.fchmod(locked.fileno(), real_index.stat().st_mode & 0o777)
            if any(line and line[0] != "H"
                   for line in git(project, "ls-files", "-v", "-z", "--", *paths, index=index).split("\0")):
                raise Blocked("task index flags changed; preserve the commit and index")
            for tree in (record["base"], journal["commit"]):
                if not git(project, "diff", "--cached", "--name-only", "-z", tree, "--", *paths, index=index):
                    break
            else:
                raise Blocked("task index entries changed; preserve the commit and index")
            git(project, "reset", "--no-refresh", journal["commit"], "--", *paths, index=index)
            require_current_head(project, record, [journal["commit"]])
            locked.write(index.read_bytes())
            locked.flush()
            os.fsync(locked.fileno())
            os.replace(lock, real_index)
            replaced = True
        finally:
            if not replaced:
                lock.unlink(missing_ok=True)


def current(args):
    project, root = control(args.hub)
    task = key(args.task)
    check_owner_token(args.owner)
    with guard(root):
        state = load(root)
        require_hub(project, state)
        if task not in state["tasks"]:
            raise Blocked("unknown current task")
        record = validate_binding(root, task, state["tasks"][task], state["target"])
        if record.get("location") != "current":
            raise Blocked("task belongs to its isolated workspace")
        resources = ("task-" + task, "integration")
        owners = state["owners"]
        journal = record.get("publication")
        result = journal["commit"] if journal else None
        if args.action == "release":
            if any(owners.get(name) != args.owner for name in resources):
                raise Blocked("owner mismatch; locks preserved")
            for name in resources:
                del owners[name]
            save(root, state)
            return {"task": task, "released": True}
        if record["lifecycle"] != "open":
            raise Blocked("current task is closed")
        head = require_current_head(project, record, [record["base"], result])
        if args.action == "claim":
            claim_current(state, task, args.owner)
            save(root, state)
            return record
        if any(owners.get(name) != args.owner for name in resources):
            raise Blocked("current operation requires task and integration ownership")

        if args.backlog_file and not isinstance(record["source"], int):
            raise Blocked("backlog projection belongs only to a local backlog task")
        projection = journal["backlog"] if journal else None
        if args.backlog_file:
            path = safe_path(args.backlog_file)
            if path == project / BACKLOG_PATH or not path.is_file():
                raise Blocked("use the separate checked backlog projection")
            projected = git(project, "hash-object", "-w", "--", str(path))
            if journal and projected != projection:
                raise Blocked("backlog projection changed after commit preparation")
            projection = projected
        if isinstance(record["source"], int) and not projection:
            raise Blocked("local backlog task requires its checked Done projection")
        with tempfile.TemporaryDirectory(prefix="wf-index-") as scratch:
            folder = Path(scratch)
            if head == record["base"]:
                current_changes(project, record)
                if projection and git(project, "diff", "--cached", "--name-only", "-z",
                                      record["base"], "--", BACKLOG_PATH):
                    raise Blocked("local backlog has staged changes")
            tree = current_tree(project, record, folder, projection)
            paths = git(project, "diff-tree", "--no-commit-id", "--name-only", "--no-renames",
                        "-r", "-z", record["base"], tree).split("\0")[:-1]
            allowed = record["paths"] + ([BACKLOG_PATH] if projection else [])
            if not paths or not set(paths).issubset(allowed):
                raise Blocked("candidate is empty or exceeds the declared scope")
            if args.action == "candidate":
                return {"base": record["base"], "tree": tree, "paths": paths}
            if args.tree != tree or (journal and journal["tree"] != tree):
                raise Blocked("candidate differs from the checked tree")
            if not journal:
                if not args.message or not args.message.strip():
                    raise Blocked("local commit requires a message")
                result = git(project, "commit-tree", tree, "-p", record["base"], "-m", args.message)
                journal = {"commit": result, "tree": tree, "paths": paths, "backlog": projection,
                           "reconciled": False}
                record["publication"] = journal
                save(root, state)
            if head == record["base"]:
                require_current_head(project, record, [record["base"]])
                git(project, "update-ref", "--no-deref", "-m", "WF: publish current task",
                    "refs/heads/" + record["target"], result, record["base"])
            reconcile_current(project, record, journal, folder)
            journal["reconciled"] = True
            save(root, state)
            return journal


def finish(args):
    hub, root = control(args.hub)
    task = key(args.task)
    with guard(root):
        state = load(root)
        require_hub(hub, state)
        return finish_locked(hub, root, state, task, args)


def finish_locked(hub, root, state, task, args):
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.commit):
        raise Blocked("finish requires the exact full commit SHA")
    if state["owners"].get(f"task-{task}") != args.owner:
        raise Blocked("task owner mismatch; task remains open")
    if getattr(args, "complete", False) and state["owners"].get("integration") != args.owner:
        raise Blocked("completion requires integration ownership")
    if task not in state["tasks"]:
        raise Blocked("unknown task")
    record = validate_binding(root, task, state["tasks"][task], state["target"])
    if record.get("location") == "current":
        publication = record.get("publication", {})
        if (publication.get("commit") != args.commit or not publication.get("reconciled")
                or state["owners"].get("integration") != args.owner):
            raise Blocked("current task requires its reconciled publication and integration ownership")
    git(hub, "merge-base", "--is-ancestor", args.commit, f"refs/heads/{record['target']}")
    active = safe_path(Path(record["worktree"]) / ".wf/artifacts" / task)
    archive = safe_path(hub / ".wf/archive" / task)
    if active.exists() or not archive.is_dir():
        raise Blocked("closeout paths do not prove completion")
    if record.get("lifecycle") == "closed" and record.get("result_commit") != args.commit:
        raise Blocked("closed task commit mismatch")
    record.update(lifecycle="closed", result_commit=args.commit)
    save(root, state)
    return record


def verify_closeout(hub, task, owner, commit):
    journal = safe_path(hub / ".wf" / "closeout" / (task + ".md"))
    integration = safe_path(hub / ".wf" / "integrations" / (task + ".md"))
    confirmation = safe_path(hub / ".wf" / "closeout" / (task + ".confirmed.json"))
    archive = safe_path(hub / ".wf" / "archive" / task)
    if not journal.is_file() or not integration.is_file() or not confirmation.is_file() or not archive.is_dir():
        raise Blocked("confirmed closeout evidence missing; locks preserved")
    proof = json.loads(confirmation.read_text())
    stat = archive.stat()
    expected = {"schema": 1, "task": task, "owner": owner, "commit": commit,
                "phase": "complete", "journal_sha256": hashlib.sha256(journal.read_bytes()).hexdigest(),
                "integration_sha256": hashlib.sha256(integration.read_bytes()).hexdigest(),
                "archive_device": stat.st_dev, "archive_inode": stat.st_ino}
    if proof != expected:
        raise Blocked("closeout confirmation mismatch; locks preserved")


def complete(args):
    hub, root = control(args.hub)
    task = key(args.task)
    with guard(root) as guard_fd:
        state = load(root)
        require_hub(hub, state)
        if task not in state["tasks"]:
            raise Blocked("unknown task")
        record = validate_binding(root, task, state["tasks"][task], state["target"])
        receipt = record.get("completion")
        if receipt is not None:
            if (receipt != {"owner": args.owner, "commit": args.commit}
                    or record.get("lifecycle") != "closed" or record.get("result_commit") != args.commit):
                raise Blocked("completion identity mismatch")
            return {"task": task, "commit": args.commit, "released": True}
        verify_closeout(hub, task, args.owner, args.commit)
        args.complete = True
        record = finish_locked(hub, root, state, task, args)
        if record.get("lifecycle") != "closed" or record.get("result_commit") != args.commit:
            raise Blocked("completion requires the exact closed task and commit")
        resources = ("integration", f"task-{task}")
        if any(state["owners"].get(resource) != args.owner for resource in resources):
            raise Blocked("completion owner mismatch; locks preserved")
        verify_closeout(hub, task, args.owner, args.commit)
        hook = safe_path(hub / "scripts" / "wf-codegraph.py")
        if hook.exists():
            if not hook.is_file():
                raise Blocked("CodeGraph hook is not a regular file; locks preserved")
            try:
                result = subprocess.run([sys.executable, str(hook), args.commit], cwd=hub,
                                        text=True, capture_output=True, timeout=180, pass_fds=(guard_fd,))
                if result.stdout:
                    print(result.stdout, end="", file=sys.stderr)
                if result.stderr:
                    print(result.stderr, end="", file=sys.stderr)
                if result.returncode:
                    print(f"Warning: CodeGraph refresh exited {result.returncode}", file=sys.stderr)
            except (OSError, subprocess.SubprocessError) as error:
                print(f"Warning: CodeGraph refresh incomplete ({error})", file=sys.stderr)
        verify_closeout(hub, task, args.owner, args.commit)
        for resource in resources:
            del state["owners"][resource]
        record["completion"] = {"owner": args.owner, "commit": args.commit}
        save(root, state)
    return {"task": task, "commit": args.commit, "released": True}


def prove_retirement(hub, record, source):
    result = record["result_commit"]
    if not isinstance(result, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", result):
        raise Blocked("retirement requires the exact recorded integration commit")
    git(hub, "merge-base", "--is-ancestor", result, f"refs/heads/{record['target']}")
    head = git(source, "rev-parse", "HEAD")
    if git(source, "status", "--porcelain=v1", "-z", "--untracked-files=all",
           "--ignored=matching", "--ignore-submodules=none"):
        raise Blocked("retirement requires a clean worktree, including ignored/untracked files")
    if any(line and line[0] != "H" for line in git(source, "ls-files", "-v", "-z").split("\0")):
        raise Blocked("unsupported index flags; preserve worktree")
    if any(line.startswith("160000 ") for line in git(source, "ls-files", "--stage", "-z").split("\0")):
        raise Blocked("submodule worktree requires separate cleanup")
    for marker in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "sequencer"):
        if (source / git(source, "rev-parse", "--git-path", marker)).exists():
            raise Blocked("unfinished Git operation; preserve worktree")
    for entry in worktree_entries(hub):
        path = Path(entry[0].removeprefix("worktree "))
        if path == source and any(line.startswith("locked") for line in entry[1:]):
            raise Blocked("locked worktree; preserve it")
        if path != source and path.is_relative_to(source):
            raise Blocked("nested registered worktree; preserve it")
    git(hub, "merge-base", "--is-ancestor", record["base"], head)
    # Ordinary merge/fast-forward: source commit is reachable in recorded result.
    # Squash: prove that replaying the complete source diff on the recorded
    # result's parent reconstructs its exact tree, not today's moving target.
    try:
        git(hub, "merge-base", "--is-ancestor", head, result)
    except Blocked:
        parents = git(hub, "rev-list", "--parents", "-n", "1", result).split()
        if len(parents) != 2:
            raise Blocked("cannot prove source integration into the recorded result")
        parent = parents[1]
        git(hub, "merge-base", "--is-ancestor", record["base"], parent)
        with tempfile.TemporaryDirectory(prefix="wf-retire-") as folder:
            patch = Path(folder) / "source.patch"
            index = Path(folder) / "index"
            git(hub, "diff", "--binary", "--full-index", "--no-ext-diff", "--no-textconv",
                f"--output={patch}", record["base"], head, "--")
            git(hub, "read-tree", parent, index=index)
            if patch.stat().st_size:
                try:
                    git(hub, "apply", "--cached", "--3way", str(patch), index=index)
                except Blocked as error:
                    raise Blocked("cannot prove source integration: patch replay failed") from error
            if git(hub, "write-tree", index=index) != git(hub, "rev-parse", f"{result}^{{tree}}"):
                raise Blocked("cannot prove source integration: replay differs from result tree")
    return {"phase": "prepared", "source_commit": head, "result_commit": result}


def retire(args):
    hub, root = control(args.hub)
    task = key(args.task)
    with guard(root):
        state = load(root)
        require_hub(hub, state)
        record = validate_binding(root, task, state["tasks"][task], state["target"], allow_pending=True)
        if record.get("location") == "current" or record.get("lifecycle") != "closed":
            raise Blocked("retire requires a closed isolated task")
        if ("task-" + task in state["owners"] or "integration" in state["owners"]
                or any(entry["task"] == task for entry in live_queue(validate_queue(state), time.time()))):
            raise Blocked("task or integration is owned or queued; preserve worktree")
        archive = safe_path(hub / ".wf/archive" / task)
        if not archive.is_dir():
            raise Blocked("retained task archive is missing")
        source = Path(record["worktree"])
        receipt = record.get("retirement")
        if receipt and receipt["phase"] == "retired":
            return record
        result = record.get("result_commit", "")
        if not isinstance(result, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", result):
            raise Blocked("retirement requires the exact recorded integration commit")
        git(hub, "merge-base", "--is-ancestor", result, f"refs/heads/{record['target']}")
        if not source.exists():
            # Only the durable, pre-removal proof can reconcile an interruption
            # after ordinary Git removal. Unknown missing paths remain errors.
            if not receipt or registered_path(hub, source):
                raise Blocked("worktree missing without prepared retirement proof")
        else:
            proof = prove_retirement(hub, record, source)
            if receipt and receipt != proof:
                raise Blocked("source changed since prepared retirement; preserve it")
            receipt = proof
        if args.check:
            return {**receipt, "worktree": str(source), "eligible": True}
        if source.exists():
            record["retirement"] = receipt
            save(root, state)
            # No force, no branch deletion, no restore/clean of user files.
            git(hub, "worktree", "remove", str(source))
        if source.exists() or registered_path(hub, source):
            raise Blocked("worktree removal incomplete; retain retirement receipt")
        record["retirement"] = {**receipt, "phase": "retired"}
        save(root, state)
        return record


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    commands = result.add_subparsers(dest="command", required=True)
    for name in ("preflight", "dependencies"):
        command = commands.add_parser(name)
        command.add_argument("--project", required=True)
    for name in ("init", "start"):
        command = commands.add_parser(name)
        command.add_argument("--hub", required=True)
        command.add_argument("--target", required=True)
        if name == "start":
            command.add_argument("--task", required=True)
            command.add_argument("--issue-repository")
            command.add_argument("--issue-number", type=int)
            command.add_argument("--in-place", action="store_true")
            command.add_argument("--backlog-id", type=int)
            command.add_argument("--owner")
            command.add_argument("--path", action="append", default=[])
            command.add_argument("--context", action="append", default=[])
    command = commands.add_parser("retarget")
    for arg in ("hub", "task", "owner", "expected-target", "target"):
        command.add_argument("--" + arg, required=True)
    command = commands.add_parser("current")
    command.add_argument("action", choices=("claim", "release", "candidate", "publish"))
    command.add_argument("--hub", required=True)
    command.add_argument("--task", required=True)
    command.add_argument("--owner", required=True)
    command.add_argument("--backlog-file")
    command.add_argument("--tree")
    command.add_argument("--message")
    command = commands.add_parser("status")
    command.add_argument("--project", required=True)
    selection = command.add_mutually_exclusive_group()
    selection.add_argument("--task")
    selection.add_argument("--all", action="store_true")
    command = commands.add_parser("retire")
    command.add_argument("--hub", required=True)
    command.add_argument("--task", required=True)
    command.add_argument("--check", action="store_true")
    for name in ("finish", "complete"):
        command = commands.add_parser(name)
        command.add_argument("--hub", required=True)
        command.add_argument("--task", required=True)
        command.add_argument("--owner", required=True)
        command.add_argument("--commit", required=True)
    for name in ("lock", "unlock"):
        command = commands.add_parser(name)
        command.add_argument("--hub", required=True)
        command.add_argument("--resource", required=True)
        command.add_argument("--owner", required=True)
    command = commands.add_parser("queue")
    command.add_argument("action", choices=("enqueue", "acquire", "cancel", "status"))
    command.add_argument("--hub", required=True)
    command.add_argument("--task", required=True)
    command.add_argument("--owner", required=True)
    command.add_argument("--ticket", type=int)
    command = commands.add_parser("backlog")
    command.add_argument("action", choices=("read", "write"))
    command.add_argument("--hub", required=True)
    command.add_argument("--expected")
    command.add_argument("--input")
    return result


def main():
    args = parser().parse_args()
    try:
        if args.command == "lock":
            value = ownership(args)
        elif args.command == "unlock":
            value = ownership(args, release=True)
        else:
            value = globals()[args.command](args)
        print(json.dumps(value, indent=2))
    except (Blocked, OSError, UnicodeError, ValueError, TypeError, AttributeError, KeyError) as error:
        print(f"WF blocked: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
