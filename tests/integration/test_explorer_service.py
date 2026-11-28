from unittest.mock import Mock

import pytest

from integration import (
    DiagnosticsSnapshot,
    ReadOnlyExplorerService,
    SnapshotUnavailableError,
)
from exploration.interfaces import InventorySnapshot, RoomSnapshot


def test_room_snapshot_delegates_to_provider():
    expected = RoomSnapshot("kitchen", ("north",), ("lamp",))
    provider = Mock()
    provider.create_room_snapshot.return_value = expected

    service = ReadOnlyExplorerService(provider)

    assert service.room_snapshot() is expected
    provider.create_room_snapshot.assert_called_once_with()


def test_inventory_snapshot_delegates_to_provider():
    expected = InventorySnapshot(("key",))
    provider = Mock()
    provider.create_inventory_snapshot.return_value = expected

    service = ReadOnlyExplorerService(provider)

    assert service.inventory_snapshot() is expected
    provider.create_inventory_snapshot.assert_called_once_with()


def test_diagnostics_snapshot_delegates_to_provider():
    expected = DiagnosticsSnapshot(turn_count=7)
    provider = Mock()
    provider.create_diagnostics_snapshot.return_value = expected

    service = ReadOnlyExplorerService(provider)

    assert service.diagnostics_snapshot() is expected
    provider.create_diagnostics_snapshot.assert_called_once_with()


def test_service_does_not_cache_snapshots():
    first = InventorySnapshot(("key",))
    second = InventorySnapshot(("key", "lamp"))

    provider = Mock()
    provider.create_inventory_snapshot.side_effect = [first, second]

    service = ReadOnlyExplorerService(provider)

    assert service.inventory_snapshot() is first
    assert service.inventory_snapshot() is second
    assert provider.create_inventory_snapshot.call_count == 2


def test_provider_exception_propagates_unchanged():
    error = SnapshotUnavailableError("inventory unavailable")
    provider = Mock()
    provider.create_inventory_snapshot.side_effect = error

    service = ReadOnlyExplorerService(provider)

    with pytest.raises(SnapshotUnavailableError) as caught:
        service.inventory_snapshot()

    assert caught.value is error
