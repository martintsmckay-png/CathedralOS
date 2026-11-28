"""PZ-004.5: fail-closed offline launcher gated by PZ-PRE-001 preflight."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from pz_pre_001_preflight import PreflightError, evaluate_preflight


PROTOCOL_VERSION = "PZ-004.5"
SubprocessRunner = Callable[..., subprocess.CompletedProcess[Any]]


def _reason(code: str, message: str, **details: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {"code": code, "message": message}
    if details:
        entry["details"] = details
    return entry


def _build_offline_env() -> dict[str, str]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PIP_NO_INDEX"] = "1"
    return env


def launch_offline_runtime(
    project_root: Path,
    audit_report_path: Path,
    entrypoint: Path | None = None,
    args: list[str] | None = None,
    runner: SubprocessRunner = subprocess.run,
) -> dict[str, Any]:
    """
    Verify preflight from a saved PZ-004.1 report and launch the approved local
    runtime in a separate subprocess only when preflight allows it.
    """
    root = Path(project_root).resolve()
    target_entry = Path(entrypoint) if entrypoint is not None else (root / "pantry_zork.py")
    extra_args = list(args) if args is not None else []

    audit_id: str | None = None
    audit_digest: str | None = None
    reasons: list[dict[str, Any]] = []

    try:
        preflight_res = evaluate_preflight(root, audit_report_path)
    except PreflightError as exc:
        return {
            "protocol_version": PROTOCOL_VERSION,
            "launched_at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "project_root": str(root),
            "audit_report_path": str(Path(audit_report_path)),
            "audit_id": None,
            "audit_digest": None,
            "entrypoint": str(target_entry),
            "mode": "DENIED",
            "launched": False,
            "returncode": None,
            "offline_guarantee_claimed": False,
            "reasons": [
                _reason("PREFLIGHT_ERROR", f"Preflight verification failed: {exc}")
            ],
        }

    audit_id = preflight_res.get("audit_id")
    audit_digest = preflight_res.get("audit_digest")

    if not preflight_res.get("allowed"):
        reasons.extend(preflight_res.get("reasons", []))

    resolved_entry: Path | None = None
    try:
        if target_entry.is_symlink():
            reasons.append(
                _reason(
                    "ENTRYPOINT_SYMLINK_FORBIDDEN",
                    "Runtime entrypoint must not be a symlink.",
                    path=str(target_entry),
                )
            )
        else:
            resolved_entry = target_entry.resolve()
            if not resolved_entry.is_relative_to(root):
                reasons.append(
                    _reason(
                        "ENTRYPOINT_OUTSIDE_PROJECT",
                        "Runtime entrypoint must reside inside project_root.",
                        entrypoint=str(resolved_entry),
                        project_root=str(root),
                    )
                )
            elif resolved_entry.suffix != ".py" or not resolved_entry.is_file():
                reasons.append(
                    _reason(
                        "ENTRYPOINT_MISSING",
                        "Approved local runtime entrypoint file not found.",
                        path=str(resolved_entry),
                    )
                )
    except OSError as exc:
        reasons.append(
            _reason(
                "ENTRYPOINT_UNREADABLE",
                "Could not inspect runtime entrypoint path.",
                path=str(target_entry),
                error=str(exc),
            )
        )

    if reasons or resolved_entry is None:
        return {
            "protocol_version": PROTOCOL_VERSION,
            "launched_at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
            "project_root": str(root),
            "audit_report_path": str(Path(audit_report_path)),
            "audit_id": audit_id,
            "audit_digest": audit_digest,
            "entrypoint": str(target_entry),
            "mode": "DENIED",
            "launched": False,
            "returncode": None,
            "offline_guarantee_claimed": False,
            "reasons": reasons,
        }

    cmd = [sys.executable, str(resolved_entry), *extra_args]
    completed = runner(
        cmd,
        cwd=str(root),
        env=_build_offline_env(),
        check=False,
    )

    return {
        "protocol_version": PROTOCOL_VERSION,
        "launched_at": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
        "project_root": str(root),
        "audit_report_path": str(Path(audit_report_path)),
        "audit_id": audit_id,
        "audit_digest": audit_digest,
        "entrypoint": str(resolved_entry),
        "mode": "ADVENTURE",
        "launched": True,
        "returncode": completed.returncode,
        "offline_guarantee_claimed": False,
        "reasons": [],
    }
