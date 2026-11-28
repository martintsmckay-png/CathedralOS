from pathlib import Path

import pytest

import pz_004_1_audit as audit


def make_project(root: Path) -> Path:
    (root / "world").mkdir()
    (root / "world" / "rooms.json").write_text("{}", encoding="utf-8")
    return root


def test_builtin_import_classification(tmp_path):
    assert audit.classify_import("sys", tmp_path) == "BUILTIN"


def test_stdlib_import_classification(tmp_path):
    assert audit.classify_import("json", tmp_path) == "STDLIB"


def test_local_module_classification(tmp_path):
    (tmp_path / "samplepkg").mkdir()
    (tmp_path / "samplepkg" / "__init__.py").touch()
    (tmp_path / "samplepkg" / "worker.py").touch()

    assert audit.classify_import("samplepkg.worker", tmp_path) == "LOCAL"


def test_missing_import_classification(tmp_path):
    assert (
        audit.classify_import("pz_definitely_missing_987654", tmp_path)
        == "MISSING"
    )


def test_missing_world_produces_incomplete(tmp_path):
    report = audit.audit_project(tmp_path)

    assert report["status"] == "INCOMPLETE"
    assert any(
        finding["code"] == "WORLD_ROOMS_MISSING"
        for finding in report["findings"]
    )


def test_missing_import_produces_fail(tmp_path):
    make_project(tmp_path)
    (tmp_path / "probe.py").write_text(
        "import pz_definitely_missing_987654\n",
        encoding="utf-8",
    )

    report = audit.audit_project(tmp_path)

    assert report["status"] == "FAIL"


def test_syntax_error_produces_fail(tmp_path):
    make_project(tmp_path)
    (tmp_path / "broken.py").write_text(
        "def broken(:\n",
        encoding="utf-8",
    )

    report = audit.audit_project(tmp_path)

    assert report["status"] == "FAIL"


def test_evidence_write_is_exclusive(tmp_path):
    make_project(tmp_path)
    report = audit.audit_project(tmp_path)

    first_path = audit.write_audit_evidence(tmp_path, report)

    assert first_path.is_file()
    assert first_path.parent == tmp_path / "audit" / "pz004"

    with pytest.raises(FileExistsError):
        audit.write_audit_evidence(tmp_path, report)

    assert first_path.is_file()


def test_relative_from_dot_import_is_unverified(tmp_path):
    make_project(tmp_path)
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "__init__.py").touch()
    (pkg / "helper.py").touch()
    (pkg / "mod.py").write_text(
        "from . import helper\n",
        encoding="utf-8",
    )

    report = audit.audit_project(tmp_path)

    matches = [
        item for item in report["import_inventory"]
        if item["source"] == "pkg/mod.py"
    ]
    assert len(matches) == 1
    assert matches[0]["classification"] == "UNVERIFIED"
    assert report["status"] == "FAIL"


def test_relative_import_within_package_resolves_local(tmp_path):
    make_project(tmp_path)
    pkg = tmp_path / "pkg"
    pkg.mkdir()
    (pkg / "__init__.py").touch()
    (pkg / "helper.py").write_text("def run(): pass\n", encoding="utf-8")
    (pkg / "caller.py").write_text(
        "from .helper import run\n",
        encoding="utf-8",
    )

    report = audit.audit_project(tmp_path)

    matches = [
        item for item in report["import_inventory"]
        if item["source"] == "pkg/caller.py"
    ]
    assert len(matches) == 1
    assert matches[0]["classification"] == "LOCAL"
    assert report["status"] == "PASS"


def test_source_traversal_error_produces_fail(tmp_path, monkeypatch):
    make_project(tmp_path)

    def failing_walk(root, followlinks=False, onerror=None):
        error = PermissionError("simulated traversal denial")
        error.filename = str(Path(root) / "blocked")
        if onerror is not None:
            onerror(error)
        return iter(())

    monkeypatch.setattr(audit.os, "walk", failing_walk)

    report = audit.audit_project(tmp_path)

    assert report["status"] == "FAIL"
    matches = [
        item for item in report["findings"]
        if item["code"] == "SOURCE_TRAVERSAL_ERROR"
    ]
    assert len(matches) == 1
    assert matches[0]["details"]["path"].endswith("blocked")


def test_evidence_writer_rejects_non_dict_report(tmp_path):
    with pytest.raises(TypeError, match="dictionary"):
        audit.write_audit_evidence(tmp_path, None)


def test_evidence_write_failure_cleans_temp_and_omits_final_file(tmp_path, monkeypatch):
    make_project(tmp_path)
    report = audit.audit_project(tmp_path)

    real_write = audit.os.write

    def _fail_write(fd, data):
        raise OSError("Simulated disk I/O error during evidence write")

    monkeypatch.setattr(audit.os, "write", _fail_write)

    with pytest.raises(OSError, match="Simulated disk I/O error"):
        audit.write_audit_evidence(tmp_path, report)

    monkeypatch.setattr(audit.os, "write", real_write)

    out_dir = tmp_path / "audit" / "pz004"
    assert not (out_dir / f"{report['audit_id']}.json").exists()
    assert list(out_dir.glob(".tmp.*")) == []


def test_evidence_collision_preserves_original_and_cleans_temp(tmp_path):
    make_project(tmp_path)
    report = audit.audit_project(tmp_path)

    out_dir = tmp_path / "audit" / "pz004"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{report['audit_id']}.json"
    sentinel = b'{"sentinel": "original-evidence"}\n'
    target.write_bytes(sentinel)

    with pytest.raises(FileExistsError):
        audit.write_audit_evidence(tmp_path, report)

    assert target.read_bytes() == sentinel
    assert list(out_dir.glob(".tmp.*")) == []


def test_fallback_publication_write_failure_removes_partial_final_file(tmp_path, monkeypatch):
    make_project(tmp_path)
    report = audit.audit_project(tmp_path)

    real_write = audit.os.write
    real_hasattr = hasattr
    write_calls = 0

    def _fail_on_second_write(fd, data):
        nonlocal write_calls
        write_calls += 1
        if write_calls == 2:
            raise OSError("Simulated failure during fallback publication write")
        return real_write(fd, data)

    def _no_os_link(obj, name):
        if obj is audit.os and name == "link":
            return False
        return real_hasattr(obj, name)

    monkeypatch.setattr(audit.os, "write", _fail_on_second_write)
    monkeypatch.setattr("builtins.hasattr", _no_os_link)

    with pytest.raises(OSError, match="fallback publication write"):
        audit.write_audit_evidence(tmp_path, report)

    out_dir = tmp_path / "audit" / "pz004"
    assert not (out_dir / f"{report['audit_id']}.json").exists()
    assert list(out_dir.glob(".tmp.*")) == []


def test_link_error_fallback_write_failure_removes_partial_final_file(
    tmp_path, monkeypatch
):
    make_project(tmp_path)
    report = audit.audit_project(tmp_path)

    real_write = audit.os.write
    write_calls = 0

    def _fail_link(source, destination):
        raise OSError("Simulated cross-device link failure")

    def _fail_on_second_write(fd, data):
        nonlocal write_calls
        write_calls += 1
        if write_calls == 2:
            raise OSError("Simulated link-fallback publication write failure")
        return real_write(fd, data)

    monkeypatch.setattr(audit.os, "link", _fail_link, raising=False)
    monkeypatch.setattr(audit.os, "write", _fail_on_second_write)

    with pytest.raises(OSError, match="link-fallback publication write"):
        audit.write_audit_evidence(tmp_path, report)

    out_dir = tmp_path / "audit" / "pz004"
    assert not (out_dir / f"{report['audit_id']}.json").exists()
    assert list(out_dir.glob(".tmp.*")) == []


def test_fallback_collision_preserves_existing_destination_and_cleans_temp(
    tmp_path, monkeypatch
):
    make_project(tmp_path)
    report = audit.audit_project(tmp_path)

    out_dir = tmp_path / "audit" / "pz004"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{report['audit_id']}.json"
    sentinel = b'{"sentinel": "fallback-collision-preserved"}\n'
    target.write_bytes(sentinel)

    real_hasattr = hasattr

    def _no_os_link(obj, name):
        if obj is audit.os and name == "link":
            return False
        return real_hasattr(obj, name)

    monkeypatch.setattr("builtins.hasattr", _no_os_link)

    with pytest.raises(FileExistsError):
        audit.write_audit_evidence(tmp_path, report)

    assert target.read_bytes() == sentinel
    assert list(out_dir.glob(".tmp.*")) == []


def test_link_error_collision_preserves_existing_destination_and_cleans_temp(
    tmp_path, monkeypatch
):
    make_project(tmp_path)
    report = audit.audit_project(tmp_path)

    out_dir = tmp_path / "audit" / "pz004"
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{report['audit_id']}.json"
    sentinel = b'{"sentinel": "link-error-collision-preserved"}\n'
    target.write_bytes(sentinel)

    def _fail_link(source, destination):
        raise OSError("Simulated link error before destination check")

    monkeypatch.setattr(audit.os, "link", _fail_link, raising=False)

    with pytest.raises(FileExistsError):
        audit.write_audit_evidence(tmp_path, report)

    assert target.read_bytes() == sentinel
    assert list(out_dir.glob(".tmp.*")) == []
