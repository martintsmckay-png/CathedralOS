"""PZ-PRE-001: verify saved PZ-004.1 evidence without mutating project inputs."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pz_004_1_audit import PROTOCOL_VERSION, _canonical_bytes


class PreflightError(Exception):
    """Raised when a saved audit report cannot be safely verified."""


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise PreflightError(f"Duplicate JSON key detected: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise PreflightError(f"Non-standard JSON constant rejected: {value}")


def _expected_integrity_digest(report: dict[str, Any]) -> str:
    body = {key: value for key, value in report.items() if key != "integrity"}
    return hashlib.sha256(_canonical_bytes(body)).hexdigest()


def load_and_verify_audit_report(audit_report_path: Path) -> dict[str, Any]:
    """Read and verify one previously saved PZ-004.1 report."""
    path = Path(audit_report_path)

    try:
        raw_text = path.read_text(encoding="utf-8", errors="strict")
    except (OSError, UnicodeError) as exc:
        raise PreflightError(f"Could not read audit report {path}: {exc}") from exc

    try:
        report = json.loads(
            raw_text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_constant,
        )
    except json.JSONDecodeError as exc:
        raise PreflightError(f"Invalid JSON in audit report: {exc}") from exc

    if not isinstance(report, dict):
        raise PreflightError("Audit report root must be a JSON object.")

    if report.get("protocol_version") != PROTOCOL_VERSION:
        raise PreflightError("Unsupported audit report protocol.")

    integrity = report.get("integrity")
    if not isinstance(integrity, dict):
        raise PreflightError("Audit report missing integrity metadata.")

    if integrity.get("algorithm") != "sha256":
        raise PreflightError("Unsupported audit integrity algorithm.")

    actual_digest = integrity.get("digest")
    if not isinstance(actual_digest, str):
        raise PreflightError("Audit report digest is missing or invalid.")

    try:
        expected_digest = _expected_integrity_digest(report)
    except (TypeError, ValueError, OverflowError) as exc:
        raise PreflightError(
            f"Audit report cannot be canonically serialized: {exc}"
        ) from exc

    if actual_digest != expected_digest:
        raise PreflightError("Audit report SHA-256 integrity digest mismatch.")

    return report


def _reason(code: str, message: str, **details: Any) -> dict[str, Any]:
    result: dict[str, Any] = {"code": code, "message": message}
    if details:
        result["details"] = details
    return result


def evaluate_preflight(
    project_root: Path,
    audit_report_path: Path,
) -> dict[str, Any]:
    """Evaluate launch eligibility using saved evidence and read-only input checks."""

    try:
        root = Path(project_root).resolve()
    except (OSError, RuntimeError, ValueError) as exc:
        raise PreflightError(f"Invalid target project root: {exc}") from exc

    report = load_and_verify_audit_report(audit_report_path)
    reasons: list[dict[str, Any]] = []

    report_root = report.get("project_root")

    if not isinstance(report_root, str) or not report_root.strip():
        reasons.append(
            _reason(
                "AUDIT_PROJECT_ROOT_MISSING",
                "Audit report has no valid project_root.",
            )
        )
    else:
        try:
            resolved_report_root = Path(report_root).resolve()
            if resolved_report_root != root:
                reasons.append(
                    _reason(
                        "AUDIT_PROJECT_ROOT_MISMATCH",
                        "Audit report project_root does not match target project_root.",
                        report_project_root=str(resolved_report_root),
                        target_project_root=str(root),
                    )
                )
        except (OSError, RuntimeError, ValueError) as exc:
            reasons.append(
                _reason(
                    "AUDIT_PROJECT_ROOT_INVALID",
                    "Could not resolve project_root recorded in audit report.",
                    error=str(exc),
                )
            )

    audit_status = report.get("status")
    if audit_status != "PASS":
        findings = report.get("findings")
        reasons.append(
            _reason(
                "AUDIT_STATUS_NOT_PASS",
                f"Audit status is {audit_status!r}; only PASS permits launch.",
                audit_status=audit_status,
                findings_count=len(findings) if isinstance(findings, list) else 0,
            )
        )

    rooms_path = root / "world" / "rooms.json"
    rooms_exists = False
    rooms_error: str | None = None

    try:
        rooms_exists = rooms_path.is_file()
    except OSError as exc:
        rooms_error = str(exc)

    checked_paths = [
        {
            "path": "world/rooms.json",
            "exists": rooms_exists,
            "status": (
                "present" if rooms_exists
                else "unreadable" if rooms_error
                else "missing"
            ),
        }
    ]

    if rooms_error is not None:
        reasons.append(
            _reason(
                "WORLD_ROOMS_UNREADABLE",
                "Could not inspect world/rooms.json during preflight.",
                path="world/rooms.json",
                error=rooms_error,
            )
        )
    elif not rooms_exists:
        reasons.append(
            _reason(
                "WORLD_ROOMS_MISSING",
                "Required world/rooms.json is missing.",
                path="world/rooms.json",
            )
        )

    allowed = not reasons

    return {
        "protocol_version": "PZ-PRE-001",
        "evaluated_at": datetime.now(timezone.utc).isoformat(
            timespec="microseconds"
        ),
        "project_root": str(root),
        "audit_report_path": str(Path(audit_report_path)),
        "audit_id": report.get("audit_id"),
        "audit_digest": report["integrity"]["digest"],
        "allowed": allowed,
        "decision": "ALLOW" if allowed else "DENY",
        "offline_guarantee_claimed": False,
        "checked_paths": checked_paths,
        "reasons": reasons,
    }
