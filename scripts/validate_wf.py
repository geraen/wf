#!/usr/bin/env python3
"""Structural WF integrity checks. Prose meaning needs scenario evaluation."""
from __future__ import annotations

import ast
from pathlib import Path
import re
import sys


COMMANDS = {"backlog", "check", "discovery", "discussion", "evolve", "fix",
            "integrate", "implement", "learn", "merge", "plan", "prototype",
            "pr", "review", "run", "simplify", "submit", "verify", "wayfinder"}
DISCIPLINES = {"codebase-design", "diagnose", "domain-modeling", "grilling",
               "research", "retro", "review-spec", "review-standards", "tdd"}
RULES = {"runtime-access", "project-git", "identity", "consent", "ui-consent", "publication", "isolation", "capacity",
         "transitions", "quality-cycles", "evidence", "recovery-observation",
         "review-initial", "review-runtime", "review-fencing", "review-continuation",
         "findings", "review-cleanup", "archive-recovery", "documentation",
         "dependencies", "wayfinder-handoff", "diagnosis", "test-seam", "tracker",
         "material-choices", "vocabulary", "module-boundaries", "check-operations"}
EVENTS = {"git-unavailable", "recovery", "discovery-open", "discussion-needed", "discussion-accepted",
          "prototype-needed", "prototype-awaiting", "prototype-accepted",
          "wayfinder-pending", "wayfinder-complete", "discovery-complete", "light-ready",
          "plan-complete", "task-ready", "tasks-blocked", "tasks-complete", "verify-pass",
          "verify-risk-accepted", "verify-risk-unaccepted", "verify-fail", "fix-complete",
          "review-pass", "review-risk-accepted", "review-risk-unaccepted", "review-fail",
          "review-incomplete", "review-invalidated", "binding-changed", "ready-registered",
          "ready-legacy", "integration-checked", "integration-published", "integration-complete",
          "legacy-complete", "quality-exhausted", "consent-required",
          "integration-standalone-complete", "integration-awaiting-push", "issue-published", "tracker-unavailable"}
OPERATIONS = {"recovery", "binding", "readiness", "prepare", "finalize"}


def table(text, first_column):
    rows = []
    active = False
    for line in text.splitlines():
        if line.startswith("| " + first_column + " |"):
            active = True
            continue
        if active:
            if not line.startswith("|"):
                break
            cells = [cell.strip().strip("`") for cell in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r"[-: ]+", cell) for cell in cells):
                continue
            rows.append(cells)
    return rows


def slug(heading):
    return re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")


def validate(root):
    root = Path(root).resolve()
    errors = []
    def check(ok, message):
        if not ok:
            errors.append(message)
    def text(path):
        value = root / path
        if not value.is_file() or value.is_symlink():
            errors.append("missing regular resource: " + path)
            return ""
        return value.read_text(encoding="utf-8")

    for name in COMMANDS | DISCIPLINES | {""}:
        directory = "wf" + ("-" + name if name else "")
        text(directory + "/SKILL.md")
    text("gwf/SKILL.md")
    for resource in ("workflow-contract", "artifact-contract", "archive-contract", "consent-policy",
                     "parallel-policy", "multi-task-contract", "current-checkout", "agent-budget", "phase-lifecycle",
                     "evidence-contract", "test-seam-contract", "review-continuation", "security",
                     "git-policy", "path-contract", "backlog-format", "context-boundary-contract",
                     "tracker-adapter-contract", "review-baseline", "decisions-protocol", "patch-learning-contract"):
        text("_shared/" + resource + ".md")
    for resource in ("scripts/wf_evidence.py", "scripts/wf_workspace.py", "tests/test_evidence.py",
                     "tests/test_workspace.py", "tests/test_validator.py",
                     "scripts/wf_tracker.py", "tests/test_tracker.py"):
        source = text(resource)
        if source:
            try:
                tree = ast.parse(source, filename=resource)
                if resource == "scripts/wf_workspace.py":
                    check(any(isinstance(node, ast.FunctionDef) and node.name == "preflight"
                              for node in tree.body), "workspace: missing project preflight")
            except SyntaxError as error:
                errors.append(str(error))

    documents = [*root.glob("*/SKILL.md"), *root.glob("_shared/*.md"), root / "README.md"]
    for path in documents:
        if not path.is_file():
            continue
        source = path.read_text(encoding="utf-8")
        label = path.relative_to(root).as_posix()
        if path.name == "SKILL.md":
            front = re.match(r"^---\n(.*?)\n---(?:\n|$)", source, re.S)
            check(bool(front), label + ": missing frontmatter")
            if front:
                for key in ("name", "description"):
                    check(bool(re.search(r"^" + key + r":\s*\S", front[1], re.M)), label + ": missing " + key)
                check(not re.search(r"^version:", front[1], re.M), label + ": version belongs in changelog")
            if path.parent.name not in ("gwf", "wf-evolve"):
                check("../_shared/phase-lifecycle.md" in source, label + ": missing lifecycle entry")
        check(".gwf/issues" not in source, label + ": obsolete issue tracker")
        check(not re.search(r"`[/$]gwf-[a-z]", source), label + ": obsolete public spelling")
        for ref in re.findall(r"`([^`\n]+\.(?:md|py)(?:#[a-z0-9-]+)?)`", source):
            if ref.startswith((".gwf/", "docs/", "prototype/", "/")) or "/" not in ref or "<" in ref:
                continue
            target, _, anchor = ref.partition("#")
            base = root if target.startswith(("_shared/", "wf-")) else path.parent
            resolved = (base / target).resolve()
            check(resolved.is_relative_to(root) and resolved.is_file(), label + ": broken reference " + ref)
            if anchor and resolved.is_file():
                headings = [slug(h) for h in re.findall(r"^#+ (.+)$", resolved.read_text(), re.M)]
                check(anchor in headings, label + ": missing anchor " + ref)

    router = text("wf/SKILL.md")
    routes = table(router, "Command")
    found = {}
    for row in routes:
        check(len(row) == 2, "router: invalid route row")
        if len(row) != 2:
            continue
        command = row[0].removeprefix("$wf ")
        check(command not in found, "router: duplicate command " + command)
        found[command] = row[1]
    check(set(found) == COMMANDS, "router: missing or unknown command routes")
    for command, target in found.items():
        check(target == "../wf-" + command + "/SKILL.md", "router: wrong target for " + command)
    check("../wf/SKILL.md" in text("gwf/SKILL.md"), "alias: missing sole router reference")

    lifecycle = text("_shared/phase-lifecycle.md")
    owners = table(lifecycle, "Rule")
    seen = set()
    for row in owners:
        check(len(row) == 3, "owners: invalid relocation row")
        if len(row) != 3:
            continue
        rule, former, owner = row
        check(rule not in seen, "owners: duplicate owner for " + rule)
        seen.add(rule)
        check(bool(former), "owners: missing former location for " + rule)
        target, _, anchor = owner.partition("#")
        resolved = (root / "_shared" / target).resolve()
        check(resolved.is_relative_to(root) and resolved.is_file() and bool(anchor), "owners: invalid target " + owner)
        if resolved.is_file() and anchor:
            body = resolved.read_text()
            sections = re.split(r"^#+ (.+)\n", body, flags=re.M)
            matches = [sections[i + 1].strip() for i in range(1, len(sections) - 1, 2) if slug(sections[i]) == anchor]
            check(len(matches) == 1 and len(matches[0].split()) >= 8, "owners: absent/empty section " + owner)
    check(seen == RULES, "owners: missing or unknown rule ownership")

    events = table(lifecycle, "Event")
    seen = set()
    for row in events:
        check(len(row) == 5, "transitions: invalid row")
        if len(row) != 5:
            continue
        event, mode, required, action, stop = row
        check(event not in seen, "transitions: duplicate event " + event)
        seen.add(event)
        check(mode in ("any", "light", "full") and bool(required) and
              stop in ("true", "false"), "transitions: invalid event fields " + event)
        check(action in COMMANDS | {"await-user", "blocked", "stop", "recovery", "finalize", "publish", "done", "retry_exhausted"},
              "transitions: unknown next action " + action)
    check(seen == EVENTS, "transitions: missing or unknown event")
    operations = table(text("wf-check/SKILL.md"), "Operation")
    check({r[0] for r in operations if len(r) == 3} == OPERATIONS and len(operations) == len(OPERATIONS),
          "check: missing or duplicate operation")
    for skill, owner in (("tdd", "../_shared/test-seam-contract.md"),
                         ("diagnose", "../wf-fix/SKILL.md"), ("grilling", "../wf-discovery/SKILL.md"),
                         ("domain-modeling", "../wf-discovery/SKILL.md"), ("codebase-design", "../wf-implement/SKILL.md")):
        check(owner in text("wf-" + skill + "/SKILL.md"), "compatibility: missing discipline owner " + skill)
    return errors


def main():
    errors = validate(Path(sys.argv[1]) if len(sys.argv) == 2 else Path("."))
    if errors:
        print("WF validation failed:\n" + "\n".join("- " + error for error in errors))
        return 1
    print("WF validation passed (structure; semantic coverage requires scenarios)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
