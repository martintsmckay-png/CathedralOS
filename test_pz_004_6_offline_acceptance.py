import json
import subprocess
from pathlib import Path

import pytest

import pz_004_1_audit as audit
import pz_004_4_atomic_save as atomic_save
import pz_004_5_launcher as launcher
import pz_pre_001_preflight as preflight


def _build_fixture_repo(tmp_path: Path, *, include_rooms: bool = True) -> tuple[Path, Path]:
    repo = tmp_path / "pz_repo"
    repo.mkdir()
    if include_rooms:
        (repo / "world").mkdir()
        (repo / "world" / "rooms.json").write_text(
            '{"rooms": {"pantry": {"exits": {}}}}', encoding="utf-8"
        )
    (repo / "saves").mkdir()
    entry = repo / "runtime_probe.py"
    entry.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "slot = Path(sys.argv[1])\n"
        "data = json.loads(slot.read_text(encoding='utf-8'))\n"
        "print(f\"turn={data['turn']}\")\n",
        encoding="utf-8",
    )
    return repo, entry


def test_end_to_end_audit_evidence_preflight_save_and_launch(tmp_path):
    repo, entry = _build_fixture_repo(tmp_path, include_rooms=True)
    save_slot = repo / "saves" / "slot1.json"
    events: list[str] = []

    # 1. Audit
    report = audit.audit_project(repo)
    events.append("audit")
    assert report["status"] == "PASS"
    assert report["offline_guarantee_claimed"] is False

    # 2. Evidence write
    evidence_path = audit.write_audit_evidence(repo, report)
    events.append("evidence")
    assert evidence_path.is_file()

    # 3. Preflight gate
    pf = preflight.evaluate_preflight(repo, evidence_path)
    events.append("preflight")
    assert pf["allowed"] is True
    assert pf["decision"] == "ALLOW"
    assert pf["offline_guarantee_claimed"] is False

    # 4. Atomic save after successful preflight
    save_meta = atomic_save.write_save_slot(save_slot, b'{"turn": 3}\n')
    events.append("save")
    assert save_meta["replaced"] is True
    assert save_meta["durability_confirmed"] is True

    # 5. Subprocess launch reading the persisted save slot
    def _run_real_probe(cmd, **kwargs):
        events.append("launch")
        return subprocess.run(
            cmd,
            cwd=kwargs.get("cwd"),
            env=kwargs.get("env"),
            capture_output=True,
            text=True,
            check=False,
        )

    launch_res = launcher.launch_offline_runtime(
        repo,
        evidence_path,
        entrypoint=entry,
        args=[str(save_slot)],
        runner=_run_real_probe,
    )
    assert events == ["audit", "evidence", "preflight", "save", "launch"]
    assert launch_res["launched"] is True
    assert launch_res["mode"] == "ADVENTURE"
    assert launch_res["returncode"] == 0
    assert launch_res["offline_guarantee_claimed"] is False


def test_incomplete_audit_blocks_preflight_and_launch(tmp_path):
    repo, entry = _build_fixture_repo(tmp_path, include_rooms=False)
    report = audit.audit_project(repo)
    assert report["status"] == "INCOMPLETE"
    assert report["offline_guarantee_claimed"] is False
    evidence_path = audit.write_audit_evidence(repo, report)

    pf = preflight.evaluate_preflight(repo, evidence_path)
    assert pf["allowed"] is False
    assert pf["decision"] == "DENY"
    assert pf["offline_guarantee_claimed"] is False

    ran = False

    def _never_run(cmd, **kwargs):
        nonlocal ran
        ran = True
        raise AssertionError("Subprocess should not execute on INCOMPLETE audit.")

    launch_res = launcher.launch_offline_runtime(
        repo, evidence_path, entrypoint=entry, runner=_never_run
    )
    assert ran is False
    assert launch_res["launched"] is False
    assert launch_res["mode"] == "DENIED"
    assert launch_res["offline_guarantee_claimed"] is False


def test_hard_fail_audit_blocks_preflight_and_launch(tmp_path):
    repo, entry = _build_fixture_repo(tmp_path, include_rooms=True)
    (repo / "broken_module.py").write_text("def bad(:\n", encoding="utf-8")

    report = audit.audit_project(repo)
    assert report["status"] == "FAIL"
    assert report["offline_guarantee_claimed"] is False
    evidence_path = audit.write_audit_evidence(repo, report)

    pf = preflight.evaluate_preflight(repo, evidence_path)
    assert pf["allowed"] is False
    assert pf["decision"] == "DENY"
    assert pf["offline_guarantee_claimed"] is False

    ran = False

    def _never_run(cmd, **kwargs):
        nonlocal ran
        ran = True
        raise AssertionError("Subprocess should not execute on FAIL audit.")

    launch_res = launcher.launch_offline_runtime(
        repo, evidence_path, entrypoint=entry, runner=_never_run
    )
    assert ran is False
    assert launch_res["launched"] is False
    assert launch_res["mode"] == "DENIED"
    assert launch_res["offline_guarantee_claimed"] is False


def test_evidence_immutability_rejects_duplicate_write(tmp_path):
    repo, _ = _build_fixture_repo(tmp_path, include_rooms=True)
    report = audit.audit_project(repo)

    first_path = audit.write_audit_evidence(repo, report)
    original_bytes = first_path.read_bytes()

    with pytest.raises(FileExistsError):
        audit.write_audit_evidence(repo, report)

    assert first_path.read_bytes() == original_bytes


def test_tampered_evidence_fails_closed_at_preflight_and_launcher(tmp_path):
    repo, entry = _build_fixture_repo(tmp_path, include_rooms=True)
    report = audit.audit_project(repo)
    evidence_path = audit.write_audit_evidence(repo, report)

    tampered = json.loads(evidence_path.read_text(encoding="utf-8"))
    tampered["findings"].append({"code": "INJECTED", "severity": "ERROR", "message": "x"})
    evidence_path.write_text(json.dumps(tampered), encoding="utf-8")

    with pytest.raises(preflight.PreflightError):
        preflight.evaluate_preflight(repo, evidence_path)

    launch_res = launcher.launch_offline_runtime(repo, evidence_path, entrypoint=entry)
    assert launch_res["launched"] is False
    assert launch_res["mode"] == "DENIED"
    assert launch_res["offline_guarantee_claimed"] is False
    assert any(r["code"] == "PREFLIGHT_ERROR" for r in launch_res["reasons"])


def test_failed_save_preserves_prior_slot_before_launch(tmp_path, monkeypatch):
    repo, _ = _build_fixture_repo(tmp_path, include_rooms=True)
    save_slot = repo / "saves" / "slot1.json"
    initial = b'{"turn": 1}\n'
    atomic_save.write_save_slot(save_slot, initial)

    def _fail_write(fd, data):
        raise OSError("Simulated disk error")

    monkeypatch.setattr(atomic_save.os, "write", _fail_write)
    with pytest.raises(atomic_save.AtomicSaveError):
        atomic_save.write_save_slot(save_slot, b'{"turn": 2}\n')

    assert save_slot.read_bytes() == initial
    assert list((repo / "saves").glob(".tmp.*")) == []
