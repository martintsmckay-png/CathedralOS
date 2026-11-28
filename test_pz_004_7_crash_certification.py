import json
import subprocess
from pathlib import Path

import pytest

import pz_004_1_audit as audit
import pz_004_4_atomic_save as atomic_save
import pz_004_5_launcher as launcher
import pz_pre_001_preflight as preflight


def _test_harness_cleanup_stale_temps(
    directory: Path, pattern: str = ".tmp.*"
) -> list[Path]:
    """
    Test-only harness helper (not a production recovery API) to remove orphaned
    temporary staging files without touching valid save slots or audit evidence.
    """
    removed: list[Path] = []
    if not directory.is_dir():
        return removed
    for candidate in directory.glob(pattern):
        if candidate.is_file():
            candidate.unlink()
            removed.append(candidate)
    return removed


def test_interrupted_save_write_preserves_prior_state_and_allows_recovery(
    tmp_path, monkeypatch
):
    saves_dir = tmp_path / "saves"
    saves_dir.mkdir()
    slot = saves_dir / "slot1.json"

    good_state = b'{"turn": 4, "room": "pantry", "hp": 15}\n'
    atomic_save.write_save_slot(slot, good_state)
    assert slot.read_bytes() == good_state

    # Simulate an interrupted write after staging a temp file.
    real_write = atomic_save.os.write

    def _interrupt_write(fd, data):
        raise OSError("Simulated write interruption")

    monkeypatch.setattr(atomic_save.os, "write", _interrupt_write)
    with pytest.raises(atomic_save.AtomicSaveError):
        atomic_save.write_save_slot(slot, b'{"turn": 5, "room": "larder", "hp": 14}\n')
    monkeypatch.setattr(atomic_save.os, "write", real_write)

    # Prior save remains intact and valid JSON.
    assert slot.read_bytes() == good_state
    parsed = json.loads(slot.read_text(encoding="utf-8"))
    assert parsed["turn"] == 4

    # Recover with a fresh clean save.
    recovered_state = b'{"turn": 5, "room": "larder", "hp": 14}\n'
    res = atomic_save.write_save_slot(slot, recovered_state)
    assert res["replaced"] is True
    assert slot.read_bytes() == recovered_state
    assert list(saves_dir.glob(".tmp.*")) == []


def test_orphaned_temp_cleanup_does_not_remove_valid_save_or_evidence(tmp_path):
    (tmp_path / "world").mkdir()
    (tmp_path / "world" / "rooms.json").write_text('{"rooms": {}}', encoding="utf-8")
    saves_dir = tmp_path / "saves"
    saves_dir.mkdir()

    slot = saves_dir / "slot1.json"
    save_bytes = b'{"turn": 2}\n'
    atomic_save.write_save_slot(slot, save_bytes)

    report = audit.audit_project(tmp_path)
    ev_path = audit.write_audit_evidence(tmp_path, report)
    ev_bytes = ev_path.read_bytes()

    # Simulate leftover temporary files from prior crashes.
    stale_save_tmp = saves_dir / ".tmp.slot1.json.99999.deadbeef"
    stale_save_tmp.write_bytes(b"partial-save")
    stale_ev_tmp = ev_path.parent / f".tmp.{report['audit_id']}.99999.cafebabe"
    stale_ev_tmp.write_bytes(b"partial-evidence")

    removed_saves = _test_harness_cleanup_stale_temps(saves_dir)
    removed_ev = _test_harness_cleanup_stale_temps(ev_path.parent)

    assert stale_save_tmp in removed_saves
    assert stale_ev_tmp in removed_ev
    assert slot.read_bytes() == save_bytes
    assert ev_path.read_bytes() == ev_bytes


def test_evidence_preserved_across_failed_save_and_abnormal_child_exit(
    tmp_path, monkeypatch
):
    (tmp_path / "world").mkdir()
    (tmp_path / "world" / "rooms.json").write_text('{"rooms": {}}', encoding="utf-8")
    saves_dir = tmp_path / "saves"
    saves_dir.mkdir()
    entry = tmp_path / "crash_probe.py"
    entry.write_text("import sys\nsys.exit(1)\n", encoding="utf-8")

    report = audit.audit_project(tmp_path)
    ev_path = audit.write_audit_evidence(tmp_path, report)
    ev_snapshot = ev_path.read_bytes()

    pf = preflight.evaluate_preflight(tmp_path, ev_path)
    assert pf["allowed"] is True

    # Force a save failure after preflight.
    monkeypatch.setattr(
        atomic_save.os,
        "replace",
        lambda src, dst: (_ for _ in ()).throw(OSError("replace failed")),
    )
    slot = saves_dir / "slot1.json"
    with pytest.raises(atomic_save.AtomicSaveError):
        atomic_save.write_save_slot(slot, b'{"turn": 1}\n')

    # Launch a subprocess that exits abnormally (code 1).
    launch_res = launcher.launch_offline_runtime(
        tmp_path,
        ev_path,
        entrypoint=entry,
        runner=lambda cmd, **kw: subprocess.run(
            cmd, cwd=kw.get("cwd"), env=kw.get("env"), check=False
        ),
    )
    assert launch_res["launched"] is True
    assert launch_res["returncode"] == 1
    assert launch_res["offline_guarantee_claimed"] is False

    # Immutable audit evidence remains byte-for-byte unchanged.
    assert ev_path.read_bytes() == ev_snapshot
    assert list(saves_dir.glob(".tmp.*")) == []


def test_interrupted_audit_evidence_write_omits_final_and_cleans_temp(
    tmp_path, monkeypatch
):
    (tmp_path / "world").mkdir()
    (tmp_path / "world" / "rooms.json").write_text('{"rooms": {}}', encoding="utf-8")
    report = audit.audit_project(tmp_path)

    def _interrupt_audit_write(fd, data):
        raise OSError("Simulated interrupted audit evidence write")

    monkeypatch.setattr(audit.os, "write", _interrupt_audit_write)

    with pytest.raises(OSError, match="Simulated interrupted audit evidence write"):
        audit.write_audit_evidence(tmp_path, report)

    out_dir = tmp_path / "audit" / "pz004"
    assert not (out_dir / f"{report['audit_id']}.json").exists()
    assert list(out_dir.glob(".tmp.*")) == []


def test_failed_audit_publication_preserves_existing_report(tmp_path, monkeypatch):
    (tmp_path / "world").mkdir()
    (tmp_path / "world" / "rooms.json").write_text('{"rooms": {}}', encoding="utf-8")
    report = audit.audit_project(tmp_path)

    out_dir = tmp_path / "audit" / "pz004"
    out_dir.mkdir(parents=True, exist_ok=True)
    existing_report_path = out_dir / f"{report['audit_id']}.json"
    existing_bytes = b'{"protocol_version":"PZ-004.1","existing":true}\n'
    existing_report_path.write_bytes(existing_bytes)

    real_write = audit.os.write
    write_calls = 0

    def _fail_link(src, dst):
        raise OSError("Simulated link failure during evidence publication")

    def _fail_fallback_write(fd, data):
        nonlocal write_calls
        write_calls += 1
        if write_calls == 2:
            raise OSError("Simulated write failure during evidence publication")
        return real_write(fd, data)

    monkeypatch.setattr(audit.os, "link", _fail_link, raising=False)
    monkeypatch.setattr(audit.os, "write", _fail_fallback_write)

    with pytest.raises(OSError):
        audit.write_audit_evidence(tmp_path, report)

    assert existing_report_path.read_bytes() == existing_bytes
    assert list(out_dir.glob(".tmp.*")) == []
