from pathlib import Path

import pytest

import pz_004_4_atomic_save as atomic_save


def test_replaces_existing_save_slot_and_confirms_durability(tmp_path):
    slot = tmp_path / "save_slot_1.json"
    slot.write_bytes(b'{"turn": 1}\n')

    new_bytes = b'{"turn": 2}\n'
    result = atomic_save.write_save_slot(slot, new_bytes)

    assert slot.read_bytes() == new_bytes
    assert result["replaced"] is True
    assert result["bytes_written"] == len(new_bytes)
    assert result["durability_confirmed"] is True
    assert result["durability_error"] is None
    assert list(tmp_path.glob(".tmp.*")) == []


def test_missing_parent_directory_fails_without_creating_dir(tmp_path):
    missing_dir = tmp_path / "nonexistent_dir"
    slot = missing_dir / "save.json"

    with pytest.raises(atomic_save.AtomicSaveError, match="does not exist"):
        atomic_save.write_save_slot(slot, b"{}")

    assert not missing_dir.exists()


def test_write_failure_preserves_previous_save_and_cleans_temp(tmp_path, monkeypatch):
    slot = tmp_path / "save.json"
    previous = b'{"turn": 5, "hp": 10}\n'
    slot.write_bytes(previous)

    def _boom(fd, data):
        raise OSError("Simulated write error")

    monkeypatch.setattr(atomic_save.os, "write", _boom)

    with pytest.raises(atomic_save.AtomicSaveError, match="Simulated write error"):
        atomic_save.write_save_slot(slot, b'{"turn": 6, "hp": 9}\n')

    assert slot.read_bytes() == previous
    assert list(tmp_path.glob(".tmp.*")) == []


def test_directory_fsync_failure_preserves_save_and_marks_unconfirmed(
    tmp_path, monkeypatch
):
    slot = tmp_path / "save.json"
    previous = b'{"turn": 1}\n'
    slot.write_bytes(previous)

    updated = b'{"turn": 2}\n'
    real_fsync = atomic_save.os.fsync
    calls = 0

    def _fail_second_fsync(fd):
        nonlocal calls
        calls += 1
        # First fsync is on the temp file; second fsync is on the parent directory.
        if calls == 2:
            raise OSError("Simulated directory fsync failure")
        return real_fsync(fd)

    monkeypatch.setattr(atomic_save.os, "fsync", _fail_second_fsync)

    result = atomic_save.write_save_slot(slot, updated)

    assert slot.read_bytes() == updated
    assert result["replaced"] is True
    assert result["durability_confirmed"] is False
    assert "Simulated directory fsync failure" in (result["durability_error"] or "")
    assert list(tmp_path.glob(".tmp.*")) == []


def test_file_fsync_failure_preserves_previous_save_and_cleans_temp(
    tmp_path, monkeypatch
):
    slot = tmp_path / "save.json"
    previous = b'{"turn": 3, "hp": 12}\n'
    slot.write_bytes(previous)

    def _fail_first_fsync(fd):
        raise OSError("Simulated file fsync failure")

    monkeypatch.setattr(atomic_save.os, "fsync", _fail_first_fsync)

    with pytest.raises(atomic_save.AtomicSaveError, match="Simulated file fsync failure"):
        atomic_save.write_save_slot(slot, b'{"turn": 4, "hp": 11}\n')

    assert slot.read_bytes() == previous
    assert list(tmp_path.glob(".tmp.*")) == []


def test_os_replace_failure_preserves_previous_save_and_cleans_temp(
    tmp_path, monkeypatch
):
    slot = tmp_path / "save.json"
    previous = b'{"turn": 7, "hp": 8}\n'
    slot.write_bytes(previous)

    def _fail_replace(src, dst):
        raise OSError("Simulated os.replace failure")

    monkeypatch.setattr(atomic_save.os, "replace", _fail_replace)

    with pytest.raises(atomic_save.AtomicSaveError, match="Simulated os.replace failure"):
        atomic_save.write_save_slot(slot, b'{"turn": 8, "hp": 7}\n')

    assert slot.read_bytes() == previous
    assert list(tmp_path.glob(".tmp.*")) == []


def test_partial_writes_complete_full_buffer_before_replace(tmp_path, monkeypatch):
    slot = tmp_path / "save.json"
    slot.write_bytes(b'{"turn": 0}\n')

    payload = b'{"turn": 9, "inventory": ["garlic", "jar", "key"], "notes": "chunked-write"}\n'
    real_write = atomic_save.os.write
    write_chunks: list[int] = []

    def _short_write(fd, data):
        # Force at most 5 bytes written per syscall to exercise _write_all loop.
        chunk = bytes(data[:5])
        written = real_write(fd, chunk)
        write_chunks.append(written)
        return written

    monkeypatch.setattr(atomic_save.os, "write", _short_write)

    result = atomic_save.write_save_slot(slot, payload)

    assert len(write_chunks) > 1
    assert slot.read_bytes() == payload
    assert result["bytes_written"] == len(payload)
    assert result["replaced"] is True
    assert list(tmp_path.glob(".tmp.*")) == []
