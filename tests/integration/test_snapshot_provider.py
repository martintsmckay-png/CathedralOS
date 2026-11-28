from dataclasses import FrozenInstanceError

import pytest

from integration import (
    ContractViolationError,
    DiagnosticsSnapshot,
    ReadOnlySnapshotProvider,
    SnapshotUnavailableError,
    SnapshotValidationError,
)


def test_room_snapshot_copies_source_data():
    exits = ["north", "south"]
    items = ["lamp"]

    provider = ReadOnlySnapshotProvider(
        room_source=lambda: ("kitchen", exits, items)
    )

    snapshot = provider.create_room_snapshot()

    assert snapshot.room_id == "kitchen"
    assert snapshot.visible_exits == ("north", "south")
    assert snapshot.visible_items == ("lamp",)

    exits.append("east")
    items.append("key")

    assert snapshot.visible_exits == ("north", "south")
    assert snapshot.visible_items == ("lamp",)


def test_room_source_is_required():
    provider = ReadOnlySnapshotProvider()

    with pytest.raises(SnapshotUnavailableError):
        provider.create_room_snapshot()


def test_room_source_must_return_three_item_tuple():
    provider = ReadOnlySnapshotProvider(
        room_source=lambda: ("kitchen", ["north"])
    )

    with pytest.raises(ContractViolationError):
        provider.create_room_snapshot()


def test_invalid_room_data_becomes_validation_error():
    provider = ReadOnlySnapshotProvider(
        room_source=lambda: ("", ["north"], [])
    )

    with pytest.raises(SnapshotValidationError):
        provider.create_room_snapshot()


def test_inventory_snapshot_copies_source_data():
    items = ["lamp", "key"]
    provider = ReadOnlySnapshotProvider(
        inventory_source=lambda: items
    )

    snapshot = provider.create_inventory_snapshot()

    assert snapshot.items == ("lamp", "key")

    items.append("coin")
    assert snapshot.items == ("lamp", "key")


def test_inventory_source_is_required():
    provider = ReadOnlySnapshotProvider()

    with pytest.raises(SnapshotUnavailableError):
        provider.create_inventory_snapshot()


def test_invalid_inventory_data_becomes_validation_error():
    provider = ReadOnlySnapshotProvider(
        inventory_source=lambda: ["lamp", 42]
    )

    with pytest.raises(SnapshotValidationError):
        provider.create_inventory_snapshot()


def test_diagnostics_snapshot_accepts_nonnegative_integer():
    provider = ReadOnlySnapshotProvider(
        turn_source=lambda: 12
    )

    snapshot = provider.create_diagnostics_snapshot()

    assert snapshot == DiagnosticsSnapshot(turn_count=12)


@pytest.mark.parametrize("turn", [-1, True, 1.5, "12"])
def test_invalid_turn_count_becomes_validation_error(turn):
    provider = ReadOnlySnapshotProvider(
        turn_source=lambda: turn
    )

    with pytest.raises(SnapshotValidationError):
        provider.create_diagnostics_snapshot()


def test_diagnostics_source_is_required():
    provider = ReadOnlySnapshotProvider()

    with pytest.raises(SnapshotUnavailableError):
        provider.create_diagnostics_snapshot()


def test_diagnostics_snapshot_is_frozen():
    snapshot = DiagnosticsSnapshot(turn_count=5)

    with pytest.raises(FrozenInstanceError):
        snapshot.turn_count = 6


def test_unexpected_inventory_source_error_propagates():
    def fail():
        raise RuntimeError("source failure")

    provider = ReadOnlySnapshotProvider(inventory_source=fail)

    with pytest.raises(RuntimeError, match="source failure"):
        provider.create_inventory_snapshot()


def test_unexpected_room_source_error_propagates():
    def fail():
        raise TypeError("unexpected source error")

    provider = ReadOnlySnapshotProvider(room_source=fail)

    with pytest.raises(TypeError, match="unexpected source error"):
        provider.create_room_snapshot()


def test_repeated_inventory_calls_capture_fresh_data():
    items = ["lamp"]
    provider = ReadOnlySnapshotProvider(
        inventory_source=lambda: items
    )

    first = provider.create_inventory_snapshot()
    items.append("key")
    second = provider.create_inventory_snapshot()

    assert first.items == ("lamp",)
    assert second.items == ("lamp", "key")
