#!/usr/bin/env python3
"""Run the Burst-30B Copilot noninteractive runtime diagnostic matrix."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

from newsletter_experiment_common import sha256_path
from run_copilot_phase import resolve_copilot_bin


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run bounded Copilot runtime repair probes")
    parser.add_argument("--run-dir", required=True, help="Directory for diagnostic artifacts")
    parser.add_argument("--output", required=True, help="Diagnostic receipt JSON path")
    parser.add_argument("--model", default="gpt-5.5")
    parser.add_argument("--agent", default="customer_newsletter")
    parser.add_argument("--cwd", default=".")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--copilot-bin", default="copilot")
    parser.add_argument("--session-state-base", help="Override session-state directory")
    return parser.parse_args()


def utc_now() -> str:
    return dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def log_has_response(path: Path) -> bool:
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8", errors="ignore").strip()
    if not text:
        return False
    stripped_lines = [
        line
        for line in text.splitlines()
        if line.strip() and not line.startswith("[orchestrator]")
    ]
    return bool(stripped_lines)


def variant_matrix(args: argparse.Namespace, run_dir: Path) -> list[dict[str, Any]]:
    return [
        {"id": "current_wrapper", "agent": args.agent, "flags": []},
        {"id": "raw_no_agent", "agent": "", "flags": []},
        {"id": "raw_with_agent", "agent": args.agent, "flags": []},
        {"id": "silent_with_agent", "agent": args.agent, "flags": ["--silent"]},
        {
            "id": "json_with_agent",
            "agent": args.agent,
            "flags": ["--output-format", "json"],
        },
        {
            "id": "explicit_cwd_with_agent",
            "agent": args.agent,
            "flags": ["--use-copilot-cwd-flag"],
        },
        {
            "id": "log_dir_with_agent",
            "agent": args.agent,
            "flags": ["--log-level", "all", "--log-dir", str(run_dir / "copilot-logs")],
        },
        {
            "id": "name_with_agent",
            "agent": args.agent,
            "flags": ["--name", f"burst30b-{uuid.uuid4().hex[:12]}"],
        },
    ]


def classify_variant(
    variant: dict[str, Any],
    *,
    returncode: int,
    log_path: Path,
    metrics_path: Path,
) -> dict[str, Any]:
    metrics_rows = load_jsonl(metrics_path)
    metrics = metrics_rows[-1] if metrics_rows else {}
    detection = metrics.get("session_log_detection") if isinstance(metrics, dict) else {}
    missing_fields = metrics.get("missing_direct_provider_token_fields") if isinstance(metrics, dict) else []
    present_fields = metrics.get("direct_provider_token_fields_present") if isinstance(metrics, dict) else []
    response_present = log_has_response(log_path)
    bound = isinstance(detection, dict) and detection.get("status") == "bound_candidate"
    direct_fields_present = bool(present_fields) and not missing_fields
    qualifies = returncode == 0 and response_present and bound and direct_fields_present
    if qualifies:
        status = "qualified_runtime_and_telemetry"
    elif response_present and bound and missing_fields:
        status = "runtime_bound_missing_direct_token_fields"
    elif response_present and not bound:
        status = "runtime_output_without_session_binding"
    elif not response_present:
        status = "no_runtime_output"
    else:
        status = "runtime_failed"
    return {
        "variant_id": variant["id"],
        "agent": variant["agent"],
        "flags": variant["flags"],
        "exit_code": returncode,
        "status": status,
        "qualifies": qualifies,
        "response_present": response_present,
        "session_log_detection": detection,
        "direct_provider_token_fields_present": present_fields or [],
        "missing_direct_provider_token_fields": missing_fields or [],
        "log_path": str(log_path),
        "log_sha256": sha256_path(log_path) if log_path.exists() else None,
        "metrics_path": str(metrics_path),
        "session_log_path": metrics.get("session_log_path") if isinstance(metrics, dict) else None,
    }


def overall_verdict(rows: list[dict[str, Any]], selected: dict[str, Any] | None) -> str:
    if selected:
        return "runtime_repaired_with_direct_token_telemetry"
    if any(row["status"] == "runtime_bound_missing_direct_token_fields" for row in rows):
        return "runtime_repaired_missing_direct_token_fields"
    if any(row["status"] == "runtime_output_without_session_binding" for row in rows):
        return "runtime_output_session_binding_blocked"
    if rows and all(row["status"] == "no_runtime_output" for row in rows):
        return "human_auth_escalation_recommended"
    return "runtime_not_repaired"


def main() -> int:
    print("This legacy route is retired. Use make newsletter-gen with admitted public sources.", file=sys.stderr)
    return 69


if __name__ == "__main__":
    raise SystemExit(main())
