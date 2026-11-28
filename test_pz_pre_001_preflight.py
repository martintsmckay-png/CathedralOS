import hashlib
import json
from pathlib import Path

import pytest

import pz_004_1_audit as audit
import pz_pre_001_preflight as preflight


def _setup_valid_project(tmp_path):
    (tmp_path / "world").mkdir()
    (tmp_path / "world" / "rooms.json").write_text(
        '{"rooms": {"pantry": {}}}', encoding="utf-8"
    )
    (tmp_path / "game.py").write_text("import json\n", encoding="utf-8")

    report = audit.audit_project(tmp_path)
    assert report["status"] == "PASS"
    return tmp_path, audit.write_audit_evidence(tmp_path, report)


def _rewrite_report(path, mutate):
    payload = json.loads(path.read_text(encoding="utf-8"))
    mutate(payload)
    payload["integrity"]["digest"] = audit._integrity_digest(payload)
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_valid_pass_report_allows_preflight(tmp_path):
    root, ev_path = _setup_valid_project(tmp_path)
    before = (root / "world" / "rooms.json").read_bytes()

    result = preflight.evaluate_preflight(root, ev_path)

    assert result["allowed"] is True
    assert result["decision"] == "ALLOW"
    assert result["offline_guarantee_claimed"] is False
    assert result["checked_paths"][0]["status"] == "present"
    assert (root / "world" / "rooms.json").read_bytes() == before


def test_incomplete_audit_report_is_denied(tmp_path):
    (tmp_path / "game.py").write_text("import json\n", encoding="utf-8")
    report = audit.audit_project(tmp_path)
    assert report["status"] == "INCOMPLETE"
    ev_path = audit.write_audit_evidence(tmp_path, report)

    result = preflight.evaluate_preflight(tmp_path, ev_path)

    codes = {reason["code"] for reason in result["reasons"]}
    assert result["decision"] == "DENY"
    assert "AUDIT_STATUS_NOT_PASS" in codes
    assert "WORLD_ROOMS_MISSING" in codes


def test_fail_audit_report_is_denied(tmp_path):
    root, ev_path = _setup_valid_project(tmp_path)
    _rewrite_report(ev_path, lambda report: report.update(status="FAIL"))

    result = preflight.evaluate_preflight(root, ev_path)

    assert result["decision"] == "DENY"
    assert any(
        reason["code"] == "AUDIT_STATUS_NOT_PASS"
        for reason in result["reasons"]
    )


def test_digest_tampering_raises_error(tmp_path):
    root, ev_path = _setup_valid_project(tmp_path)
    payload = json.loads(ev_path.read_text(encoding="utf-8"))
    payload["integrity"]["digest"] = "0" * 64
    ev_path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(preflight.PreflightError, match="digest mismatch"):
        preflight.evaluate_preflight(root, ev_path)


def test_duplicate_key_is_rejected(tmp_path):
    root, ev_path = _setup_valid_project(tmp_path)
    raw = ev_path.read_text(encoding="utf-8")
    ev_path.write_text(
        raw.replace('"status":"PASS"', '"status":"PASS","status":"PASS"', 1),
        encoding="utf-8",
    )

    with pytest.raises(preflight.PreflightError, match="Duplicate JSON key"):
        preflight.load_and_verify_audit_report(ev_path)


def test_project_root_mismatch_is_denied(tmp_path):
    root, ev_path = _setup_valid_project(tmp_path)
    _rewrite_report(
        ev_path,
        lambda report: report.update(project_root=str(tmp_path / "other")),
    )

    result = preflight.evaluate_preflight(root, ev_path)

    assert result["decision"] == "DENY"
    assert any(
        reason["code"] == "AUDIT_PROJECT_ROOT_MISMATCH"
        for reason in result["reasons"]
    )


def test_missing_project_root_is_denied(tmp_path):
    root, ev_path = _setup_valid_project(tmp_path)
    _rewrite_report(ev_path, lambda report: report.pop("project_root"))

    result = preflight.evaluate_preflight(root, ev_path)

    assert result["decision"] == "DENY"
    assert any(
        reason["code"] == "AUDIT_PROJECT_ROOT_MISSING"
        for reason in result["reasons"]
    )


def test_nonstandard_json_constant_is_rejected(tmp_path):
    root, ev_path = _setup_valid_project(tmp_path)
    raw = ev_path.read_text(encoding="utf-8")
    raw = raw.replace('"status":"PASS"', '"status":NaN', 1)
    ev_path.write_text(raw, encoding="utf-8")

    with pytest.raises(preflight.PreflightError, match="Non-standard JSON"):
        preflight.load_and_verify_audit_report(ev_path)


def test_invalid_json_is_rejected(tmp_path):
    root, ev_path = _setup_valid_project(tmp_path)
    ev_path.write_text('{"protocol_version":', encoding="utf-8")

    with pytest.raises(preflight.PreflightError, match="Invalid JSON"):
        preflight.load_and_verify_audit_report(ev_path)
