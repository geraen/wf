#!/usr/bin/env python3
"""Read-only WF snapshots and pending-operation evidence. No stage execution."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys


class Blocked(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Blocked(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def control_path(value):
    path = Path(os.path.abspath(value))
    require(not any(p.is_symlink() for p in (path, *path.parents)), "symlink control path")
    return path


def read_json(value, *, fence=None):
    path = control_path(value)
    require(path.is_file(), "missing regular JSON input")
    def unique(pairs):
        result = {}
        for key, item in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = item
        return result
    content = path.read_text(encoding="utf-8")
    if fence is not None or not content.lstrip().startswith("{"):
        name = fence or "wf-evidence"
        blocks = re.findall(r"^```" + re.escape(name) + r"\n(.*?)\n```\s*$", content, re.M | re.S)
        require(len(blocks) == 1, f"expected one {name} JSON block")
        content = blocks[0]
    return json.loads(content, object_pairs_hook=unique)


def schema(value):
    require(isinstance(value, dict) and type(value.get("schema")) is int and
            value["schema"] == 1, "unsupported or missing evidence schema")


def relative(value):
    require(isinstance(value, str) and value and "\x00" not in value and "\\" not in value,
            "invalid relative path")
    path = PurePosixPath(value)
    require(not path.is_absolute() and value == path.as_posix() and
            all(part not in (".", "..", "") for part in value.split("/")),
            "expected normalized repository-relative path")
    return value


def source_path(root, value):
    relative(value)
    path = root / value
    require(not any(p.is_symlink() for p in path.parents if p != root.parent),
            "symlink source ancestor")
    return path


def git(root, *args):
    # Repository selectors must not override the independently bound source root.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          text=True, env={**env, "GIT_OPTIONAL_LOCKS": "0"})


def in_git_worktree(root):
    if not any(os.path.lexists(directory / ".git") for directory in (root, *root.parents)):
        return False
    inside = git(root, "rev-parse", "--is-inside-work-tree")
    require(inside.returncode == 0 and inside.stdout.strip() == "true", "cannot inspect bound Git worktree")
    return True


def readable_source(root, value, *, in_git=None):
    # Refuse ignored untracked inputs before opening them, including local secrets.
    if in_git is None:
        in_git = in_git_worktree(root)
    if not in_git:
        return
    tracked = git(root, "--literal-pathspecs", "ls-files", "--error-unmatch", "--", value)
    ignored = git(root, "check-ignore", "--no-index", "-q", "--", "./" + value)
    require(tracked.returncode in (0, 1) and ignored.returncode in (0, 1),
            "cannot establish tracking/ignore status")
    require(tracked.returncode == 0 or ignored.returncode == 1,
            "ignored untracked input is excluded; do not materialize it")


def entry(root, value, recovery=False, task=None, *, in_git=None):
    path = source_path(root, value)
    if not recovery:
        readable_source(root, value, in_git=in_git)
    try:
        info = path.lstat()
    except FileNotFoundError:
        return {"type": "missing"}
    common = {"mode": stat.S_IMODE(info.st_mode)}
    if stat.S_ISLNK(info.st_mode):
        target = os.readlink(path)
        return {**common, "type": "symlink", "target": target,
                "sha256": hashlib.sha256(os.fsencode(target)).hexdigest()}
    if stat.S_ISDIR(info.st_mode) and recovery:
        return {**common, "type": "directory", "device": info.st_dev, "inode": info.st_ino}
    require(stat.S_ISREG(info.st_mode), "scope must contain regular files, symlinks or explicit absence")
    if recovery:
        parts = PurePosixPath(value).parts
        own_report = (len(parts) == 4 and parts[:2] in ((".wf", "artifacts"), (".wf", "archive"))
                      and parts[2] == task and parts[3] in ("STATUS.md", "TASKS.md", "VERIFY.md", "REVIEW.md"))
        if not own_report:
            readable_source(root, value)
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(fd, "rb") as source:
        opened = os.fstat(source.fileno())
        require((opened.st_dev, opened.st_ino, opened.st_mode) ==
                (info.st_dev, info.st_ino, info.st_mode), "source changed before read")
        sha = hashlib.file_digest(source, "sha256").hexdigest()
        final = os.fstat(source.fileno())
    current = path.lstat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(identity(info) == identity(final) == identity(current), "source changed during read")
    return {**common, "type": "file", "sha256": sha}


def scope_paths(scope):
    schema(scope)
    require(set(scope) == {"schema", "candidate", "context"}, "invalid scope fields")
    rows = []
    seen = set()
    for role in ("candidate", "context"):
        require(isinstance(scope[role], list), "scope paths must be lists")
        for path in scope[role]:
            relative(path)
            require(path not in seen, "duplicate or ambiguous scope path")
            seen.add(path)
            rows.append((path, role))
    require(rows, "empty scope cannot establish evidence")
    return sorted(rows)


def snapshot(root, scope):
    root = control_path(root)
    require(root.is_dir(), "source root is not a directory")
    paths = scope_paths(scope)
    in_git = in_git_worktree(root)
    rows = [{"path": path, "role": role, **entry(root, path, in_git=in_git)}
            for path, role in paths]
    payload = {"schema": 1, "entries": rows}
    return {**payload, "root": str(root), "sha256": digest(payload)}


def validate_entry(value, recovery=False):
    require(isinstance(value, dict), "invalid entry")
    kind = value.get("type")
    fields = {"missing": {"type"}, "file": {"type", "mode", "sha256"},
              "symlink": {"type", "mode", "sha256", "target"}}
    if recovery:
        fields["directory"] = {"type", "mode", "device", "inode"}
    require(kind in fields and set(value) == fields[kind], "invalid entry fields/type")
    if kind != "missing":
        require(type(value["mode"]) is int and 0 <= value["mode"] <= 0o7777, "invalid mode")
    if kind in ("file", "symlink"):
        require(isinstance(value["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]),
                "invalid content digest")
    if kind == "symlink":
        require(isinstance(value["target"], str) and "\x00" not in value["target"], "invalid symlink target")
        require(hashlib.sha256(os.fsencode(value["target"])).hexdigest() == value["sha256"],
                "inconsistent symlink digest")
    if kind == "directory":
        require(all(type(value[k]) is int and value[k] >= 0 for k in ("device", "inode")),
                "invalid directory identity")


def validate_snapshot(value):
    schema(value)
    require(set(value) == {"schema", "root", "entries", "sha256"}, "invalid snapshot fields")
    require(isinstance(value["entries"], list) and value["entries"], "missing snapshot entries")
    paths = []
    for row in value["entries"]:
        require(isinstance(row, dict) and row.get("role") in ("candidate", "context"), "invalid entry role")
        paths.append(relative(row.get("path")))
        validate_entry({k: v for k, v in row.items() if k not in ("path", "role")})
    require(paths == sorted(set(paths)), "unsorted or duplicate snapshot paths")
    require(isinstance(value["root"], str) and Path(value["root"]).is_absolute(), "invalid snapshot root")
    require(value["sha256"] == digest({"schema": 1, "entries": value["entries"]}), "snapshot digest mismatch")


def compare(before, after):
    validate_snapshot(before)
    validate_snapshot(after)
    old = {row["path"]: row for row in before["entries"]}
    new = {row["path"]: row for row in after["entries"]}
    changes = []
    for path in sorted(old.keys() | new.keys()):
        a, b = old.get(path), new.get(path)
        if a != b:
            fields = sorted(k for k in (a or {}).keys() | (b or {}).keys() if (a or {}).get(k) != (b or {}).get(k))
            changes.append({"path": path, "before": a, "after": b, "fields": fields})
    return {"schema": 1, "status": "changed" if changes else "unchanged", "changes": changes}


def rows_for(root, path, item_id):
    value = source_path(root, path)
    require(not value.is_symlink() and value.is_file(), "backlog must be a regular file")
    readable_source(root, path)
    section = None
    rows = []
    for line in value.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        match = re.match(r"^\s*\|\s*([1-9][0-9]*)\s*\|", line)
        if section in ("Open", "Done") and match and int(match[1]) == item_id:
            rows.append({"section": section, "row": line})
    require(len(rows) <= 1, "duplicate selected backlog ID")
    return rows[0] if rows else {"section": None, "row": None}


def observed_state(expected, roots, task):
    require(isinstance(expected, dict) and set(expected) == {"files", "refs", "backlog"}, "invalid state fields")
    observed = {}
    intended = {}
    for kind, fields in (("files", {"root", "path", "entry"}),
                         ("refs", {"root", "ref", "sha"}),
                         ("backlog", {"root", "path", "id", "section", "row"})):
        require(isinstance(expected[kind], list), "state observations must be lists")
        for item in expected[kind]:
            require(isinstance(item, dict) and set(item) == fields and item["root"] in roots,
                    "invalid state observation")
            root = roots[item["root"]]
            if kind == "files":
                relative(item["path"])
                validate_entry(item["entry"], recovery=True)
                identity = (kind, item["root"], item["path"])
                actual, wanted = entry(root, item["path"], recovery=True, task=task), item["entry"]
            elif kind == "refs":
                require(isinstance(item["ref"], str) and item["ref"].startswith("refs/heads/") and
                        git(root, "check-ref-format", item["ref"]).returncode == 0, "invalid local branch ref")
                require(item["sha"] is None or (isinstance(item["sha"], str) and
                        re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", item["sha"])), "invalid ref SHA")
                require(git(root, "rev-parse", "--git-dir").returncode == 0, "cannot inspect repository")
                exists = git(root, "show-ref", "--verify", "--quiet", item["ref"])
                require(exists.returncode in (0, 1), "cannot inspect repository/ref")
                sha = None
                if exists.returncode == 0:
                    result = git(root, "rev-parse", "--verify", item["ref"] + "^{commit}")
                    require(result.returncode == 0, "ref changed or does not identify a commit")
                    sha = result.stdout.strip()
                identity = (kind, item["root"], item["ref"])
                actual, wanted = sha, item["sha"]
            else:
                relative(item["path"])
                require(type(item["id"]) is int and item["id"] > 0, "invalid backlog ID")
                require((item["section"] is None and item["row"] is None) or
                        (item["section"] in ("Open", "Done") and isinstance(item["row"], str) and
                         re.match(r"^\s*\|\s*" + str(item["id"]) + r"\s*\|", item["row"]) and
                         "\n" not in item["row"] and "\r" not in item["row"]), "invalid expected backlog row")
                identity = (kind, item["root"], item["path"], item["id"])
                actual, wanted = rows_for(root, item["path"], item["id"]), {k: item[k] for k in ("section", "row")}
            require(identity not in intended, "duplicate state observation")
            observed[identity], intended[identity] = actual, wanted
    require(intended, "missing operation evidence")
    return observed, intended


def check_state(journal, task, owner, roots):
    schema(journal)
    require(set(journal) == {"schema", "task", "owner", "operation", "roots", "before", "after"},
            "invalid pending-operation fields")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}", task or "") and
            journal["task"] == task and owner and journal["owner"] == owner, "task/owner mismatch")
    require(isinstance(journal["operation"], str) and journal["operation"].strip(), "missing operation identity")
    require(isinstance(roots, dict) and roots and journal["roots"] == roots, "root binding mismatch")
    checked = {}
    for name, value in roots.items():
        require(isinstance(name, str) and isinstance(value, str), "invalid root binding")
        path = control_path(value)
        require(str(path) == value and path.is_dir(), "invalid bound root")
        checked[name] = path
    actual_before, before = observed_state(journal["before"], checked, task)
    actual_after, after = observed_state(journal["after"], checked, task)
    require(before.keys() == after.keys(), "before/after observation membership differs")
    require(before != after, "operation has no distinguishable before/after state")
    if actual_before != actual_after:
        return {"schema": 1, "status": "conflict", "reason": "state changed during observation"}
    status = "before" if actual_before == before else "after" if actual_after == after else "conflict"
    return {"schema": 1, "status": status, "operation": journal["operation"],
            "mismatches": [list(k) for k in before if actual_before[k] != before[k] and actual_before[k] != after[k]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("snapshot", "compare"):
        command = commands.add_parser(name)
        command.add_argument("--root", required=True)
        command.add_argument("--scope", required=True)
        if name == "compare":
            command.add_argument("--snapshot", required=True)
    command = commands.add_parser("check-state")
    for name in ("journal", "task", "owner", "roots"):
        command.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        if args.command == "check-state":
            result = check_state(read_json(args.journal), args.task, args.owner, read_json(args.roots))
        else:
            result = snapshot(args.root, read_json(args.scope))
            if args.command == "compare":
                result = compare(read_json(args.snapshot), result)
        print(json.dumps(result, sort_keys=True, ensure_ascii=True, indent=2))
        return 2 if result.get("status") in ("changed", "conflict") else 0
    except (Blocked, OSError, ValueError, TypeError, KeyError) as error:
        print(json.dumps({"schema": 1, "status": "blocked", "reason": str(error)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
