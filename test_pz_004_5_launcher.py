import json
import subprocess
from pathlib import Path

import pz_004_1_audit as audit
import pz_004_5_launcher as launcher
import pz_pre_001_preflight as preflight


def _prepare_valid_launch_env(tmp_path: Path) -> tuple[Path, Path, Path]:
    (tmp_path / "world").mkdir()
    (tmp_path / "world" / "rooms.json").write_text('{"rooms": {}}', encoding="utf-8")
    entry = tmp_path / "pantry_zork.py"
    entry.write_text("print('ok')\n", encoding="utf-8")
    report = audit.audit_project(tmp_path)
    ev_path = audit.write_audit_evidence(tmp_path, report)
    return tmp_path, ev_path, entry


def test_allowed_preflight_launches_subprocess_in_adventure_mode(tmp_path):
    root, ev_path, entry = _prepare_valid_launch_env(tmp_path)
    recorded: dict = {}

    def fake_runner(cmd, **kwargs):
        recorded["cmd"] = cmd
        recorded["cwd"] = kwargs.get("cwd")
        return subprocess.CompletedProcess(cmd, 0)

    result = launcher.launch_offline_runtime(
        root, ev_path, entrypoint=entry, args=["--offline"], runner=fake_runner
    )

    assert result["launched"] is True
    assert result["mode"] == "ADVENTURE"
    assert result["returncode"] == 0
    assert result["offline_guarantee_claimed"] is False
    assert recorded["cmd"][-2:] == [str(entry.resolve()), "--offline"]
    assert recorded["cwd"] == str(root.resolve())


def test_denied_preflight_blocks_launch_without_running_subprocess(tmp_path):
    (tmp_path / "pantry_zork.py").write_text("print('ok')\n", encoding="utf-8")
    report = audit.audit_project(tmp_path)
    assert report["status"] == "INCOMPLETE"
    ev_path = audit.write_audit_evidence(tmp_path, report)

    called = False

    def fail_if_called(cmd, **kwargs):
        nonlocal called
        called = True
        raise AssertionError("Subprocess must not run when preflight denies launch.")

    result = launcher.launch_offline_runtime(tmp_path, ev_path, runner=fail_if_called)

    assert called is False
    assert result["launched"] is False
    assert result["mode"] == "DENIED"
    assert result["returncode"] is None
    assert any(r["code"] == "AUDIT_STATUS_NOT_PASS" for r in result["reasons"])


def test_tampered_report_denies_launch_safely(tmp_path):
    root, ev_path, _ = _prepare_valid_launch_env(tmp_path)
    data = json.loads(ev_path.read_text(encoding="utf-8"))
    data["integrity"]["digest"] = "f" * 64
    ev_path.write_text(json.dumps(data), encoding="utf-8")

    result = launcher.launch_offline_runtime(root, ev_path)
    assert result["launched"] is False
    assert result["mode"] == "DENIED"
    assert any(r["code"] == "PREFLIGHT_ERROR" for r in result["reasons"])


def test_missing_entrypoint_blocks_launch(tmp_path):
    (tmp_path / "world").mkdir()
    (tmp_path / "world" / "rooms.json").write_text('{"rooms": {}}', encoding="utf-8")
    report = audit.audit_project(tmp_path)
    ev_path = audit.write_audit_evidence(tmp_path, report)

    result = launcher.launch_offline_runtime(tmp_path, ev_path)
    assert result["launched"] is False
    assert result["mode"] == "DENIED"
    assert any(r["code"] == "ENTRYPOINT_MISSING" for r in result["reasons"])


def test_entrypoint_outside_project_root_blocks_launch(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "world").mkdir()
    (root / "world" / "rooms.json").write_text('{"rooms": {}}', encoding="utf-8")

    outside_script = tmp_path / "outside.py"
    outside_script.write_text("print('outside')\n", encoding="utf-8")

    report = audit.audit_project(root)
    ev_path = audit.write_audit_evidence(root, report)

    result = launcher.launch_offline_runtime(root, ev_path, entrypoint=outside_script)
    assert result["launched"] is False
    assert result["mode"] == "DENIED"
    assert any(r["code"] == "ENTRYPOINT_OUTSIDE_PROJECT" for r in result["reasons"])


def test_nonzero_subprocess_returncode_is_propagated(tmp_path):
    root, ev_path, entry = _prepare_valid_launch_env(tmp_path)

    def failing_runner(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 2)

    result = launcher.launch_offline_runtime(
        root, ev_path, entrypoint=entry, runner=failing_runner
    )
    assert result["launched"] is True
    assert result["mode"] == "ADVENTURE"
    assert result["returncode"] == 2


def test_symlinked_entrypoint_blocks_launch(tmp_path):
    root, ev_path, entry = _prepare_valid_launch_env(tmp_path)
    link = root / "linked_runtime.py"
    link.symlink_to(entry)

    result = launcher.launch_offline_runtime(
        root, ev_path, entrypoint=link
    )

    assert result["launched"] is False
    assert result["mode"] == "DENIED"
    assert any(
        r["code"] == "ENTRYPOINT_SYMLINK_FORBIDDEN"
        for r in result["reasons"]
    )
