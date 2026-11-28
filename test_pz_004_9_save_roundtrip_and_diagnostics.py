import json
import subprocess
from pathlib import Path

import pz_004_1_audit as audit
import pz_004_4_atomic_save as atomic_save
import pz_004_5_launcher as launcher
import pz_pre_001_preflight as preflight


def _prepare_repo(tmp_path: Path) -> tuple[Path, Path, Path]:
    repo = tmp_path / "pz0049_repo"
    repo.mkdir()
    (repo / "world").mkdir()
    (repo / "world" / "rooms.json").write_text(
        '{"rooms": {"pantry": {"exits": {}}}}', encoding="utf-8"
    )
    (repo / "saves").mkdir()
    entry = repo / "roundtrip_probe.py"
    entry.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "slot = Path(sys.argv[1])\n"
        "payload = json.loads(slot.read_text(encoding='utf-8'))\n"
        "assert isinstance(payload.get('turn'), int) and payload['turn'] >= 0\n"
        "print(f\"ok turn={payload['turn']}\")\n",
        encoding="utf-8",
    )
    evidence_path = audit.write_audit_evidence(repo, audit.audit_project(repo))
    return repo, entry, evidence_path


def test_save_slot_roundtrip_and_launcher_diagnostics(tmp_path):
    repo, entry, evidence_path = _prepare_repo(tmp_path)
    slot = repo / "saves" / "slot_roundtrip.json"

    assert preflight.evaluate_preflight(repo, evidence_path)["allowed"] is True

    state_bytes = (json.dumps({"turn": 7, "room": "pantry"}) + "\n").encode("utf-8")
    save_meta = atomic_save.write_save_slot(slot, state_bytes)
    assert save_meta["durability_confirmed"] is True

    restored = json.loads(slot.read_text(encoding="utf-8"))
    assert restored == {"turn": 7, "room": "pantry"}

    child_results = {}

    def capturing_runner(cmd, **kw):
        completed = subprocess.run(
            cmd,
            cwd=kw.get("cwd"),
            env=kw.get("env"),
            capture_output=True,
            text=True,
            check=False,
        )
        child_results["stdout"] = completed.stdout
        child_results["stderr"] = completed.stderr
        return completed

    res = launcher.launch_offline_runtime(
        repo,
        evidence_path,
        entrypoint=entry,
        args=[str(slot)],
        runner=capturing_runner,
    )
    assert res["launched"] is True
    assert res["returncode"] == 0
    assert res["offline_guarantee_claimed"] is False
    assert "ok turn=7" in child_results["stdout"]


def test_missing_entrypoint_reports_clear_denial_and_keeps_offline_false(tmp_path):
    repo, _, evidence_path = _prepare_repo(tmp_path)
    missing_entry = repo / "does_not_exist.py"

    res = launcher.launch_offline_runtime(repo, evidence_path, entrypoint=missing_entry)
    assert res["launched"] is False
    assert res["mode"] == "DENIED"
    assert res["offline_guarantee_claimed"] is False
    assert len(res["reasons"]) >= 1
