from unittest.mock import Mock

import pytest

from integration import (
    DiagnosticsSnapshot,
    ReadOnlyConsumerAdapter,
    SnapshotUnavailableError,
)
from exploration.interfaces import InventorySnapshot, RoomSnapshot


def test_room_snapshot_forwards_to_service():
    expected = RoomSnapshot("kitchen", ("north",), ("lamp",))
    service = Mock()
    service.room_snapshot.return_value = expected

    adapter = ReadOnlyConsumerAdapter(service)

    assert adapter.room_snapshot() is expected
    service.room_snapshot.assert_called_once_with()


def test_inventory_snapshot_forwards_to_service():
    expected = InventorySnapshot(("key",))
    service = Mock()
    service.inventory_snapshot.return_value = expected

    adapter = ReadOnlyConsumerAdapter(service)

    assert adapter.inventory_snapshot() is expected
    service.inventory_snapshot.assert_called_once_with()


def test_diagnostics_snapshot_forwards_to_service():
    expected = DiagnosticsSnapshot(turn_count=7)
    service = Mock()
    service.diagnostics_snapshot.return_value = expected

    adapter = ReadOnlyConsumerAdapter(service)

    assert adapter.diagnostics_snapshot() is expected
    service.diagnostics_snapshot.assert_called_once_with()


def test_service_exception_propagates_unchanged():
    error = SnapshotUnavailableError("snapshot unavailable")
    service = Mock()
    service.room_snapshot.side_effect = error

    adapter = ReadOnlyConsumerAdapter(service)

    with pytest.raises(SnapshotUnavailableError) as caught:
        adapter.room_snapshot()

    assert caught.value is error


def test_adapter_does_not_cache_snapshots():
    first = InventorySnapshot(("key",))
    second = InventorySnapshot(("key", "lamp"))

    service = Mock()
    service.inventory_snapshot.side_effect = [first, second]

    adapter = ReadOnlyConsumerAdapter(service)

    assert adapter.inventory_snapshot() is first
    assert adapter.inventory_snapshot() is second
    assert service.inventory_snapshot.call_count == 2
