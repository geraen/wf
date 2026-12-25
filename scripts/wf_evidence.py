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



# The established GitHub Wayfinder index has two explicit tables of edges.
# Older/custom Markdown layouts remain subject to the original manual checks.
class UnsupportedWayfinder(Blocked):
    pass


def wayfinder_records(root, map_path):
    relative(map_path)
    parts = PurePosixPath(map_path).parts
    require(len(parts) == 4 and parts[:2] == (".wf", "wayfinders")
            and parts[3] == "MAP.md" and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", parts[2]),
            "expected exact Wayfinder map path")
    path = control_path(Path(root) / map_path)
    require(path.is_file(), "missing regular Wayfinder MAP.md")
    directory = control_path(path.parent / "decisions")
    # No unrelated maps are read. Reject unsafe numbered records before opening.
    records = {}
    if directory.exists():
        require(directory.is_dir(), "invalid Wayfinder decisions directory")
        for item in sorted(directory.iterdir()):
            if not re.match(r"^[0-9]", item.name):
                continue
            require(re.fullmatch(r"[0-9]+[-_][A-Za-z0-9][A-Za-z0-9_.-]*\.md", item.name),
                    "ambiguous numbered Wayfinder record")
            item = control_path(item)
            require(item.is_file(), "missing regular Wayfinder decision record")
            records["decisions/" + item.name] = item
    raw = path.read_bytes()
    return raw, records


def parse_wayfinder_github_index(text, paths):
    indexes = list(re.finditer(r"^## Decision index[ \t]*$", text, re.M))
    require(len(indexes) == 1, "missing or duplicate Wayfinder Decision index")
    section = re.split(r"^## [^\n]+$", text[indexes[0].end():], maxsplit=1, flags=re.M)[0]
    headings = re.findall(r"^### (.+)$", section, re.M)
    if headings != ["Decision → Issues", "Issue → Decisions"]:
        raise UnsupportedWayfinder("unsupported index layout; run existing full manual checks")
    early, left, right = re.split(r"^### (?:Decision → Issues|Issue → Decisions)\s*$",
                                  section, flags=re.M)
    require(not early.strip(), "unparsed content before Decision → Issues")
    decision_to_items = {}
    lines = list(filter(str.strip, left.splitlines()))
    if lines == ["—"] and not paths:
        lines = []
    for line in lines:
        match = re.fullmatch(r"- \[([^\]]+)\]\(([^)]+)\)\s+—\s+.+\s+→\s+(.+)", line)
        if match is None:
            raise UnsupportedWayfinder("unsupported Decision → Issues row syntax; run full manual checks")
        label, path, association = match.groups()
        relative(path)
        require(label == path and path in paths and path not in decision_to_items,
                "unknown, unsafe or duplicate indexed decision: " + path)
        if association == "all":
            decision_to_items[path] = None
        elif re.fullmatch(r"none\s*(?:\(.+\)|[·—:]\s*\S.+)", association):
            decision_to_items[path] = set()
        else:
            ids = association.split(", ")
            require(all(re.fullmatch(r"#[1-9][0-9]*", i) for i in ids)
                    and len(set(ids)) == len(ids), "invalid or duplicate Issue association")
            decision_to_items[path] = {"issue:" + i[1:] for i in ids}
    require(set(decision_to_items) == set(paths), "decision index does not match numbered records")
    rows = [line.strip() for line in right.splitlines() if line.strip()]
    require(len(rows) >= 2 and all(v.startswith("|") and v.endswith("|") for v in rows),
            "missing Issue → Decisions table")
    cells = [[v.strip() for v in row[1:-1].split("|")] for row in rows]
    if cells[0] != ["Issue", "Задача", "Решения", "Следующий шаг"]:
        raise UnsupportedWayfinder("unsupported Issue → Decisions table header; run full manual checks")
    require(len(cells[1]) == 4 and all(re.fullmatch(r"[-:]+", v) for v in cells[1]),
            "invalid Issue → Decisions table separator")
    item_to_decisions = {}
    for row in cells[2:]:
        require(len(row) == 4 and re.fullmatch(r"#[1-9][0-9]*", row[0]),
                "invalid Issue → Decisions row")
        item = "issue:" + row[0][1:]
        require(item not in item_to_decisions, "duplicate Issue association: " + item)
        values = row[2].split(", ") if row[2] != "none" else []
        require(all(re.fullmatch(r"`[^`]+`", value) for value in values),
                "invalid Issue decision paths")
        selected = [value[1:-1] for value in values]
        for value in selected:
            relative(value)
        require(len(set(selected)) == len(selected) and set(selected) <= set(paths),
                "unknown or duplicate Issue decision path")
        item_to_decisions[item] = set(selected)
    for path, items in decision_to_items.items():
        expected = set(item_to_decisions) if items is None else items
        observed = {item for item, selected in item_to_decisions.items() if path in selected}
        require(expected == observed, "conflicting bidirectional association: " + path)
    return item_to_decisions


def wayfinder_check(root, map_path, backend, task=None, expected_map=None, expected_decisions=()):
    require(backend in ("github", "local"), "unknown Wayfinder backend")
    raw, records = wayfinder_records(root, map_path)
    if backend != "github":
        raise UnsupportedWayfinder("local/legacy index requires existing full manual checks")
    index = parse_wayfinder_github_index(raw.decode("utf-8"), set(records))
    if task is not None:
        require(re.fullmatch(r"issue:[1-9][0-9]*", task) and task in index,
                "missing or invalid exact Issue association")
    selected = index[task] if task is not None else set(records)
    hashes = {}
    for name, path in records.items():
        # Check readability of all indexed records; hash only selected inputs.
        with path.open("rb") as source:
            if name in selected:
                hashes[name] = hashlib.sha256(source.read()).hexdigest()
            else:
                source.read(1)
    map_hash = hashlib.sha256(raw).hexdigest()
    if expected_map is not None or expected_decisions:
        require(expected_map is not None and re.fullmatch(r"[0-9a-f]{64}", expected_map),
                "missing or malformed saved map SHA-256")
        expected = {}
        for value in expected_decisions:
            path, sep, digest_ = value.partition("=")
            require(sep and path not in expected and re.fullmatch(r"[0-9a-f]{64}", digest_),
                    "malformed or duplicate saved decision SHA-256")
            expected[path] = digest_
        require(set(expected) == set(hashes), "saved decision path membership differs")
        require(expected_map == map_hash, "Wayfinder map SHA-256 changed")
        require(expected == hashes, "Wayfinder decision SHA-256 changed: " +
                ", ".join(sorted(name for name in hashes if expected[name] != hashes[name])))
    return {"schema": 1, "status": "valid", "backend": backend, "map": map_path,
            "map_sha256": map_hash, "task": task, "record_count": len(records),
            "item_count": len(index), "association_count": sum(map(len, index.values())),
            "decisions": hashes}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("snapshot", "compare"):
        command = commands.add_parser(name)
        command.add_argument("--root", required=True)
        command.add_argument("--scope", required=True)
        if name == "compare":
            command.add_argument("--snapshot", required=True)
    command = commands.add_parser("wayfinder-check")
    command.add_argument("--root", required=True)
    command.add_argument("--map", required=True)
    command.add_argument("--backend", choices=("github", "local"), required=True)
    command.add_argument("--task")
    command.add_argument("--expected-map")
    command.add_argument("--expected-decision", action="append", default=[])
    command = commands.add_parser("check-state")
    for name in ("journal", "task", "owner", "roots"):
        command.add_argument("--" + name, required=True)
    args = parser.parse_args()
    try:
        if args.command == "check-state":
            result = check_state(read_json(args.journal), args.task, args.owner, read_json(args.roots))
        elif args.command == "wayfinder-check":
            result = wayfinder_check(args.root, args.map, args.backend, args.task,
                                     args.expected_map, args.expected_decision)
        else:
            result = snapshot(args.root, read_json(args.scope))
            if args.command == "compare":
                result = compare(read_json(args.snapshot), result)
        print(json.dumps(result, sort_keys=True, ensure_ascii=True, indent=2))
        return 2 if result.get("status") in ("changed", "conflict") else 0
    except UnsupportedWayfinder as error:
        print(json.dumps({"schema": 1, "status": "unsupported", "reason": str(error)}))
        return 2
    except (Blocked, OSError, ValueError, TypeError, KeyError) as error:
        print(json.dumps({"schema": 1, "status": "blocked", "reason": str(error)}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
