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
import subprocess
import sys
import tempfile
import time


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


def git(project, *args):
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    result = subprocess.run(["git", "-C", str(project), *args], text=True,
                            capture_output=True, env={**env, "GIT_OPTIONAL_LOCKS": "0"})
    if result.returncode:
        raise Blocked(result.stderr.strip() or f"git failed: {' '.join(args)}")
    return result.stdout.strip()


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
        yield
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


def validate_binding(root, task, record, target):
    key(task)
    if not isinstance(record, dict):
        raise Blocked("invalid task binding")
    if record.get("target") != target or record.get("branch") != f"wf/{task}":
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
    expected = safe_path(root / "worktrees" / task)
    if record.get("worktree") != str(expected):
        raise Blocked("task worktree does not match registry location")
    if record.get("state") != "active":
        raise Blocked("interrupted task start; preserve partial state and inspect before recovery")
    actual, actual_root = control(expected)
    if actual != expected or actual_root != root:
        raise Blocked("worktree repository identity changed")
    if git(expected, "symbolic-ref", "--short", "HEAD") != record.get("branch"):
        raise Blocked("worktree branch does not match task binding")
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
    if config.get("backend") == "github" and repository is None:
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


def start(args):
    hub, root = control(args.hub)
    task = key(args.task)
    with guard(root):
        state = load(root)
        require_hub(hub, state)
        migration = safe_path(hub / ".gwf/operations/tracker-migration.json")
        if migration.exists() and json.loads(migration.read_text()).get("phase") != "complete":
            raise Blocked("tracker migration pending; finish migration before starting tasks")
        tracker = issue_binding(args, hub)
        target = branch(hub, args.target)
        if target != state["target"]:
            raise Blocked("target differs from registered target")
        if task in state["tasks"]:
            if state["tasks"][task].get("tracker") != tracker:
                raise Blocked("task tracker identity mismatch")
            if state["tasks"][task].get("lifecycle") == "closed":
                raise Blocked("task is already closed; reopening requires a new task")
            return validate_binding(root, task, state["tasks"][task], state["target"])
        worktree = safe_path(root / "worktrees" / task)
        task_branch = f"wf/{task}"
        if worktree.exists():
            raise Blocked("worktree destination already exists; preserve it")
        refs = git(hub, "for-each-ref", "--format=%(refname)", f"refs/heads/{task_branch}")
        if refs:
            raise Blocked("task branch already exists; preserve it")
        base = git(hub, "rev-parse", f"refs/heads/{target}^{{commit}}")
        record = {"worktree": str(worktree), "branch": task_branch,
                  "base": base, "target": target, "state": "preparing", "lifecycle": "open"}
        if tracker is not None:
            record["tracker"] = tracker
        state["tasks"][task] = record
        save(root, state)
        worktree.parent.mkdir(exist_ok=True)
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
        if record.get("lifecycle", "open") != "open":
            raise Blocked("closed task cannot enter integration queue")
        queue = validate_queue(state)
        target_head = git(project, "rev-parse", state["target"]) if args.action == "acquire" else None
        now = time.time()
        entries = live_queue(queue, now)
        if args.action == "status":
            return {"entries": [{**entry, "position": index + 1} for index, entry in enumerate(entries)],
                    "integration_owner": state["owners"].get("integration")}
        resource = "task-" + task
        owners = state["owners"]
        if owners.get("integration") == args.owner and owners.get(resource) == args.owner:
            return {"status": "acquired", "task": task, "target_head": git(project, "rev-parse", state["target"])}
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
            if args.action == "acquire" and position == 1 and "integration" not in owners and resource not in owners:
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
            if resource == "integration" and live_queue(validate_queue(state), time.time()):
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


def finish(args):
    hub, root = control(args.hub)
    task = key(args.task)
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.commit):
        raise Blocked("finish requires the exact full commit SHA")
    with guard(root):
        state = load(root)
        require_hub(hub, state)
        if state["owners"].get(f"task-{task}") != args.owner:
            raise Blocked("task owner mismatch; task remains open")
        if task not in state["tasks"]:
            raise Blocked("unknown task")
        record = validate_binding(root, task, state["tasks"][task], state["target"])
        git(hub, "merge-base", "--is-ancestor", args.commit, f"refs/heads/{state['target']}")
        active = safe_path(Path(record["worktree"]) / ".gwf/artifacts" / task)
        archive = safe_path(hub / ".gwf/archive" / task)
        if active.exists() or not archive.is_dir():
            raise Blocked("closeout paths do not prove completion")
        if record.get("lifecycle") == "closed" and record.get("result_commit") != args.commit:
            raise Blocked("closed task commit mismatch")
        record.update(lifecycle="closed", result_commit=args.commit)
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
    command = commands.add_parser("status")
    command.add_argument("--project", required=True)
    selection = command.add_mutually_exclusive_group()
    selection.add_argument("--task")
    selection.add_argument("--all", action="store_true")
    command = commands.add_parser("finish")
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
    except (Blocked, OSError, UnicodeError, ValueError, TypeError, AttributeError) as error:
        print(f"WF blocked: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
