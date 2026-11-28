import os
import subprocess
import sys
from pathlib import Path

import pz_004_1_audit as audit
import pz_004_5_launcher as launcher
import pz_pre_001_preflight as preflight


def _prepare_valid_env(tmp_path: Path):
    (tmp_path / "world").mkdir()
    rooms = tmp_path / "world" / "rooms.json"
    rooms.write_text('{"rooms": {}}\n', encoding="utf-8")

    entry = tmp_path / "pantry_zork.py"
    entry.write_text("print('child-ok')\n", encoding="utf-8")

    report = audit.audit_project(tmp_path)
    evidence = audit.write_audit_evidence(tmp_path, report)
    return tmp_path, rooms, evidence, entry


def test_launcher_child_environment_flags_and_parent_environment(tmp_path):
    root, _, evidence, entry = _prepare_valid_env(tmp_path)
    parent_before = dict(os.environ)
    recorded = {}

    def fake_runner(cmd, **kwargs):
        recorded["cmd"] = cmd
        recorded["cwd"] = kwargs["cwd"]
        recorded["env"] = kwargs["env"]
        return subprocess.CompletedProcess(cmd, 0)

    result = launcher.launch_offline_runtime(
        root, evidence, entrypoint=entry, runner=fake_runner
    )

    assert result["launched"] is True
    assert recorded["cwd"] == str(root.resolve())
    assert recorded["env"]["PYTHONDONTWRITEBYTECODE"] == "1"
    assert recorded["env"]["PIP_NO_INDEX"] == "1"
    assert dict(os.environ) == parent_before


def test_preflight_and_launch_preserve_world_and_audit_evidence(tmp_path):
    root, rooms, evidence, entry = _prepare_valid_env(tmp_path)
    rooms_before = rooms.read_bytes()
    evidence_before = evidence.read_bytes()

    preflight_result = preflight.evaluate_preflight(root, evidence)
    assert preflight_result["allowed"] is True

    def fake_runner(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0)

    launch_result = launcher.launch_offline_runtime(
        root, evidence, entrypoint=entry, runner=fake_runner
    )

    assert launch_result["launched"] is True
    assert rooms.read_bytes() == rooms_before
    assert evidence.read_bytes() == evidence_before


def test_launcher_starts_a_real_separate_child_process(tmp_path):
    root, _, evidence, entry = _prepare_valid_env(tmp_path)

    child_code = (
        "import os, sys; "
        "print(f'child-pid={os.getpid()}'); "
        "print(f'child-cwd={os.getcwd()}'); "
        "print('child-ok')"
    )
    entry.write_text(child_code, encoding="utf-8")

    result = launcher.launch_offline_runtime(root, evidence, entrypoint=entry)

    assert result["launched"] is True
    assert result["returncode"] == 0
