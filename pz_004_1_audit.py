"""PZ-004.1: static, offline project audit and exclusive evidence writer."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import secrets
import sys
import sysconfig
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROTOCOL_VERSION = "PZ-004.1"
MIN_FREE_BYTES = 10 * 1024 * 1024
OUTPUT_DIR = Path("audit") / "pz004"

EXCLUDED_DIRS = {
    ".git", ".cargo", "target", "venv", "quarantine",
    "evidence", "__pycache__", ".pytest_cache",
}
EXCLUDED_FILES = {
    "pz_004_1_audit.py",  # The auditor does not audit itself.
}
BACKUP_SUFFIXES = (".bak", ".backup", ".old", "~")


def _canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _integrity_digest(report: dict) -> str:
    body = {key: value for key, value in report.items() if key != "integrity"}
    return hashlib.sha256(_canonical_bytes(body)).hexdigest()


def _module_candidates(base: Path, module_name: str) -> list[Path]:
    parts = module_name.split(".")
    if not parts or any(not part.isidentifier() for part in parts):
        return []

    stem = base.joinpath(*parts)
    return [
        stem.with_name(stem.name + ".py"),
        stem / "__init__.py",
        stem,  # Namespace-package directory.
    ]


def _contains_module(base: Path, module_name: str) -> bool:
    for candidate in _module_candidates(base, module_name):
        try:
            if candidate.is_file():
                return True
            if candidate.is_dir():
                return True
        except OSError:
            continue
    return False


def _package_roots() -> list[Path]:
    paths = sysconfig.get_paths()
    roots: list[Path] = []
    for key in ("purelib", "platlib"):
        raw = paths.get(key)
        if not raw:
            continue
        try:
            resolved = Path(raw).resolve()
        except (OSError, RuntimeError):
            continue
        if resolved not in roots:
            roots.append(resolved)
    return roots


def classify_import(module_name: str, project_root: Path) -> str:
    """Classify an import without importing or executing it."""
    if not isinstance(module_name, str) or not module_name:
        return "UNVERIFIED"

    root_name = module_name.split(".", 1)[0]

    if root_name in sys.builtin_module_names:
        return "BUILTIN"

    if root_name in getattr(sys, "stdlib_module_names", set()):
        return "STDLIB"

    try:
        root = Path(project_root).resolve()
    except (OSError, RuntimeError):
        return "UNVERIFIED"

    if _contains_module(root, module_name):
        return "LOCAL"

    for lib_root in _package_roots():
        try:
            if lib_root == root:
                continue
            if _contains_module(lib_root, module_name):
                return "INSTALLED"
        except (OSError, RuntimeError):
            continue

    if module_name.startswith("."):
        return "UNVERIFIED"

    return "MISSING"


def _source_files(root: Path, walk_errors: list[dict]):
    def record_error(exc: OSError) -> None:
        walk_errors.append({
            "path": str(exc.filename) if exc.filename else str(root),
            "error": str(exc),
        })

    for current, dirs, files in os.walk(
        root, followlinks=False, onerror=record_error
    ):
        current_path = Path(current)

        dirs[:] = [
            name for name in dirs
            if name not in EXCLUDED_DIRS
            and not name.startswith(".venv")
            and not name.endswith(".bak")
            and not (current_path / name).is_symlink()
        ]

        # Preserve the existing baseline and keep generated PZ evidence
        # outside the source inventory.
        if current_path == root / "audit":
            dirs[:] = [
                name for name in dirs
                if name not in {"baseline", "pz004"}
            ]

        for filename in files:
            file_path = current_path / filename
            if filename in EXCLUDED_FILES:
                continue
            if filename.endswith(BACKUP_SUFFIXES):
                continue
            if file_path.is_symlink() or file_path.suffix != ".py":
                continue
            yield file_path


def _finding(code: str, severity: str, message: str, **details) -> dict:
    result = {
        "code": code,
        "severity": severity,
        "message": message,
    }
    if details:
        result["details"] = details
    return result


def _resolve_relative_target(
    root: Path, source_rel: str, level: int, module: str | None
) -> str | None:
    """Resolve relative import only when explicit __init__.py markers verify package context."""
    if level <= 0 or module is None:
        return None

    rel_parent = Path(source_rel).parent
    pkg_parts = [] if rel_parent == Path(".") else list(rel_parent.parts)
    if not pkg_parts:
        return None

    # Every traversed package directory up to the target base must contain __init__.py.
    up_steps = level - 1
    if up_steps >= len(pkg_parts):
        return None

    for depth in range(len(pkg_parts), len(pkg_parts) - level, -1):
        pkg_dir = root.joinpath(*pkg_parts[:depth])
        try:
            if not (pkg_dir / "__init__.py").is_file():
                return None
        except OSError:
            return None

    base_parts = pkg_parts[: len(pkg_parts) - up_steps]
    target_parts = base_parts + [part for part in module.split(".") if part]
    return ".".join(target_parts) if target_parts else None


def audit_project(project_root: Path) -> dict:
    """Audit Python source and required world data without executing code."""
    root = Path(project_root).resolve()
    findings: list[dict] = []
    import_inventory: list[dict] = []
    hard_error = False
    walk_errors: list[dict] = []

    try:
        usage = os.statvfs(root)
        free_bytes = usage.f_bavail * usage.f_frsize
        if free_bytes < MIN_FREE_BYTES:
            findings.append(_finding(
                "LOW_DISK_SPACE", "ERROR",
                "Available disk space is below the configured minimum.",
                available_bytes=free_bytes,
                required_bytes=MIN_FREE_BYTES,
            ))
            hard_error = True
    except OSError as exc:
        findings.append(_finding(
            "DISK_SPACE_UNVERIFIED", "ERROR",
            "Could not verify available disk space.",
            error=str(exc),
        ))
        hard_error = True

    world_file = root / "world" / "rooms.json"
    if not world_file.is_file():
        findings.append(_finding(
            "WORLD_ROOMS_MISSING", "INCOMPLETE",
            "Required world/rooms.json is missing.",
            path="world/rooms.json",
        ))

    for path in sorted(_source_files(root, walk_errors)):
        relative = path.relative_to(root).as_posix()

        try:
            source = path.read_text(encoding="utf-8", errors="strict")
        except (OSError, UnicodeError) as exc:
            findings.append(_finding(
                "SOURCE_READ_ERROR", "ERROR",
                "Could not read source file as UTF-8.",
                path=relative,
                error=str(exc),
            ))
            hard_error = True
            continue

        try:
            tree = ast.parse(source, filename=relative)
        except SyntaxError as exc:
            findings.append(_finding(
                "SOURCE_SYNTAX_ERROR", "ERROR",
                "Python source failed static syntax parsing.",
                path=relative,
                line=exc.lineno,
                offset=exc.offset,
                error=exc.msg,
            ))
            hard_error = True
            continue

        for node in ast.walk(tree):
            imports = []

            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append((alias.name, classify_import(alias.name, root)))

            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    resolved_target = _resolve_relative_target(
                        root, relative, node.level, node.module
                    )
                    if resolved_target is None:
                        module_name = "." * node.level + (node.module or "")
                        classification = "UNVERIFIED"
                    else:
                        module_name = resolved_target
                        classification = classify_import(module_name, root)
                else:
                    module_name = node.module or ""
                    classification = classify_import(module_name, root)

                imports.append((module_name, classification))

            for module_name, classification in imports:
                import_inventory.append({
                    "source": relative,
                    "line": node.lineno,
                    "module": module_name,
                    "classification": classification,
                })

                if classification in {"MISSING", "UNVERIFIED"}:
                    findings.append(_finding(
                        "IMPORT_" + classification,
                        "ERROR",
                        "Import could not be verified by static resolution.",
                        source=relative,
                        line=node.lineno,
                        module=module_name,
                        classification=classification,
                    ))
                    hard_error = True

    for item in walk_errors:
        findings.append(_finding(
            "SOURCE_TRAVERSAL_ERROR", "ERROR",
            "Could not completely traverse the project source tree.",
            path=item["path"],
            error=item["error"],
        ))
        hard_error = True

    if hard_error:
        status = "FAIL"
    elif any(item["code"] == "WORLD_ROOMS_MISSING" for item in findings):
        status = "INCOMPLETE"
    else:
        status = "PASS"

    timestamp = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    report = {
        "protocol_version": PROTOCOL_VERSION,
        "audit_id": (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            + "-"
            + secrets.token_hex(8)
        ),
        "created_at": timestamp,
        "project_root": str(root),
        "status": status,
        "findings": findings,
        "import_inventory": import_inventory,
        "offline_guarantee_claimed": False,
        "integrity": {
            "algorithm": "sha256",
            "scope": "canonical JSON report excluding integrity field",
            "digest": "",
        },
    }
    report["integrity"]["digest"] = _integrity_digest(report)
    return report


def write_audit_evidence(project_root: Path, report: dict) -> Path:
    """Write one immutable audit report; never overwrite an existing file."""
    if not isinstance(report, dict):
        raise TypeError("Audit report must be a dictionary.")

    if report.get("protocol_version") != PROTOCOL_VERSION:
        raise ValueError("Unsupported audit protocol version.")

    integrity = report.get("integrity")
    if not isinstance(integrity, dict):
        raise ValueError("Missing report integrity metadata.")

    expected = _integrity_digest(report)
    if integrity.get("algorithm") != "sha256" or integrity.get("digest") != expected:
        raise ValueError("Audit report integrity verification failed.")

    audit_id = report.get("audit_id")
    if not isinstance(audit_id, str) or not audit_id:
        raise ValueError("Invalid audit_id.")
    if any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in audit_id):
        raise ValueError("Unsafe audit_id.")

    root = Path(project_root).resolve()
    output_dir = root / OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    destination = output_dir / f"{audit_id}.json"
    temp_path = output_dir / f".tmp.{audit_id}.{os.getpid()}.{secrets.token_hex(4)}"
    payload = _canonical_bytes(report) + b"\n"

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY

    fd = os.open(temp_path, flags, 0o600)
    published = False
    try:
        view = memoryview(payload)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError("Evidence write made no progress.")
            view = view[written:]
        os.fsync(fd)
        os.close(fd)
        fd = -1

        # Publish without overwriting an existing destination; handle platforms without os.link.
        if destination.exists():
            raise FileExistsError(f"Audit evidence already exists: {destination}")

        if hasattr(os, "link"):
            try:
                os.link(temp_path, destination)
                published = True
                os.unlink(temp_path)
            except OSError as exc:
                if isinstance(exc, FileExistsError):
                    raise
                if destination.exists():
                    raise FileExistsError(f"Audit evidence already exists: {destination}") from exc
                synced_bytes = temp_path.read_bytes()
                pub_fd = -1
                owns_destination = False
                try:
                    pub_fd = os.open(destination, flags, 0o600)
                    owns_destination = True
                    pub_view = memoryview(synced_bytes)
                    while pub_view:
                        w = os.write(pub_fd, pub_view)
                        if w <= 0:
                            raise OSError("Published evidence write made no progress.")
                        pub_view = pub_view[w:]
                    os.fsync(pub_fd)
                    os.close(pub_fd)
                    pub_fd = -1
                except Exception:
                    if pub_fd >= 0:
                        try:
                            os.close(pub_fd)
                        except OSError:
                            pass
                    if owns_destination and destination.exists():
                        try:
                            destination.unlink()
                        except OSError:
                            pass
                    raise
                published = True
                os.unlink(temp_path)
        else:
            synced_bytes = temp_path.read_bytes()
            pub_fd = -1
            owns_destination = False
            try:
                pub_fd = os.open(destination, flags, 0o600)
                owns_destination = True
                pub_view = memoryview(synced_bytes)
                while pub_view:
                    w = os.write(pub_fd, pub_view)
                    if w <= 0:
                        raise OSError("Published evidence write made no progress.")
                    pub_view = pub_view[w:]
                os.fsync(pub_fd)
                os.close(pub_fd)
                pub_fd = -1
            except Exception:
                if pub_fd >= 0:
                    try:
                        os.close(pub_fd)
                    except OSError:
                        pass
                if owns_destination and destination.exists():
                    try:
                        destination.unlink()
                    except OSError:
                        pass
                raise
            published = True
            os.unlink(temp_path)
    finally:
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        if not published and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass

    # Directory fsync confirms the new directory entry's durability.
    # If this fails after publication, preserve the final report and surface the error.
    directory_fd = os.open(output_dir, os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)

    return destination
