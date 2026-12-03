#!/usr/bin/env python3
"""Read-only diagnostics for the structured summary in a new REVIEW.md."""
from __future__ import annotations

import argparse
import json
import re
import sys
import time

from wf_evidence import Blocked, read_json, require, validate_snapshot


FIELDS = {"schema", "run_id", "epoch", "input_sha256", "diff_sha256", "mode", "verdict",
          "truncated", "coverage", "findings", "accepted_risks", "verifier"}
PASSING = {"pass", "pass_with_accepted_risk"}
AXES = {"spec", "standards"}
SECURITY = "security_regression"
PASS_STATES = {"complete", "missing", "incomplete", "timeout", "idle_timeout", "parse_failed",
               "unknown", "failed", "invalidated", "truncated"}
FINDING_STATES = {"new", "confirmed", "rejected", "resolved", "reopened", "unresolved"}
CLOSED_FINDINGS = {"rejected", "resolved"}
VERIFIER_RESULTS = {"confirmed", "rejected", "unresolved"}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def record(value, fields):
    return isinstance(value, dict) and value.keys() == fields


def shape(summary):
    require(record(summary, FIELDS), "invalid wf-review fields")
    require(type(summary["schema"]) is int and summary["schema"] == 1, "unsupported wf-review schema")
    epoch = summary["epoch"]
    require(text(summary["run_id"]) and (text(epoch) or (type(epoch) is int and epoch > 0)),
            "missing run identity")
    for field in ("input_sha256", "diff_sha256"):
        require(text(summary[field]) and re.fullmatch(r"[0-9a-f]{64}", summary[field]), f"invalid {field}")
    require(summary["mode"] in ("light", "full") and type(summary["truncated"]) is bool,
            "invalid review mode or overflow flag")
    require(text(summary["verdict"]) and summary["verdict"] in PASSING | {"fail", "incomplete", "invalidated"},
            "unknown review verdict")


def validate(summary, expected, snapshot):
    shape(summary)
    shape(expected)
    validate_snapshot(snapshot)
    require(summary["input_sha256"] == snapshot["sha256"], "report and wf-evidence snapshot differ")
    for field in sorted(FIELDS - {"schema"}):
        require(summary[field] == expected[field], f"run ledger mismatch: {field}")

    coverage = summary["coverage"]
    require(isinstance(coverage, dict) and AXES <= coverage.keys() <= AXES | {SECURITY},
            "missing or unknown review axis")
    require(summary["mode"] != "full" or SECURITY in coverage, "full review requires Security/Regression coverage")
    for row in coverage.values():
        require(record(row, {"action", "status", "evidence"}) and row["action"] in ("full", "targeted", "reuse")
                and text(row["status"]) and row["status"] in PASS_STATES, "invalid coverage record")
        require(text(row["evidence"]) or (row["evidence"] is None and row["status"] != "complete"),
                "missing coverage evidence")

    findings = summary["findings"]
    require(isinstance(findings, dict), "invalid finding ledger")
    for finding_id, finding in findings.items():
        require(text(finding_id) and record(finding, {"class", "state"})
                and finding["class"] in ("blocker", "risk", "optional") and text(finding["state"])
                and finding["state"] in FINDING_STATES, "invalid finding record")
    accepted = summary["accepted_risks"]
    require(isinstance(accepted, list) and all(text(item) for item in accepted) and len(set(accepted)) == len(accepted),
            "invalid risk acceptance list")
    require(all(item in findings and findings[item]["class"] == "risk" for item in accepted),
            "risk acceptance without a recorded risk")

    verifier = summary["verifier"]
    if verifier is not None:
        require(record(verifier, {"status", "results"}) and text(verifier["status"])
                and verifier["status"] in PASS_STATES, "invalid verifier record")
        results = verifier["results"]
        require(isinstance(results, dict) and results.keys() <= findings.keys()
                and all(text(result) and result in VERIFIER_RESULTS for result in results.values()),
                "invalid verifier results")
        require(verifier["status"] != "complete" or results.keys() == findings.keys(), "verifier coverage incomplete")

    if summary["verdict"] not in PASSING:
        return
    require(not summary["truncated"] and all(row["status"] == "complete" for row in coverage.values()),
            "passing verdict with incomplete or truncated coverage")
    active = {key: finding for key, finding in findings.items() if finding["state"] not in CLOSED_FINDINGS}
    require(all(finding["class"] == "optional" or
                (finding["class"] == "risk" and finding["state"] in ("confirmed", "reopened"))
                for finding in active.values()), "passing verdict with blocker or unresolved risk")
    risks = {key for key, finding in active.items() if finding["class"] == "risk"}
    require(risks == set(accepted) and bool(risks) == (summary["verdict"] == "pass_with_accepted_risk"),
            "passing verdict with missing or inconsistent risk acceptance")
    if summary["mode"] == "full" and findings:
        require(verifier is not None and verifier["status"] == "complete", "required verifier incomplete or missing")
        require(all(result != "unresolved" or findings[key]["class"] == "optional"
                    for key, result in verifier["results"].items()), "passing verdict with unresolved verifier finding")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True)
    parser.add_argument("--run", required=True, help="ReviewRun manifest containing independent review_shadow facts")
    args = parser.parse_args()
    started = time.perf_counter()
    result = {"schema": 1, "status": "valid"}
    try:
        summary = read_json(args.report, fence="wf-review")
        run = read_json(args.run)
        require(isinstance(run, dict) and "review_shadow" in run, "missing run ledger for review shadow")
        validate(summary, run["review_shadow"], read_json(args.report, fence="wf-evidence"))
    except (Blocked, OSError, TypeError, ValueError) as error:
        result.update(status="invalid", error=str(error))
    result["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 3)
    print(json.dumps(result))
    return 0 if result["status"] == "valid" else 2


if __name__ == "__main__":
    sys.exit(main())
