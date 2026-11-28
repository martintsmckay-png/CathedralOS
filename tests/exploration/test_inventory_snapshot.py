from dataclasses import FrozenInstanceError

import pytest

from exploration.interfaces import InventorySnapshot
from exploration.inventory_snapshot import capture_inventory
from exploration.state_view import SnapshotValidationError


def test_inventory_snapshot_copies_source_collection():
    source = ["key", "lantern"]

    snapshot = capture_inventory(source)

    source.append("apple")

    assert snapshot == InventorySnapshot(
        items=("key", "lantern"),
    )


def test_inventory_snapshot_is_frozen():
    snapshot = capture_inventory(["key"])

    with pytest.raises(FrozenInstanceError):
        snapshot.items = ("lantern",)


def test_inventory_items_are_immutable():
    snapshot = capture_inventory(["key"])

    with pytest.raises(AttributeError):
        snapshot.items.append("lantern")


def test_non_string_inventory_item_is_rejected():
    with pytest.raises(SnapshotValidationError):
        capture_inventory(["key", 42])


def test_string_is_not_accepted_as_inventory_sequence():
    with pytest.raises(SnapshotValidationError):
        capture_inventory("key")


def test_inventory_iteration_failure_is_normalized():
    from collections.abc import Sequence

    class BrokenSequence(Sequence):
        def __getitem__(self, index):
            raise RuntimeError("inventory unavailable")

        def __len__(self):
            return 1

    with pytest.raises(SnapshotValidationError):
        capture_inventory(BrokenSequence())
