from dataclasses import FrozenInstanceError

import pytest

from exploration.interfaces import RoomSnapshot
from exploration.room_snapshot import capture_room
from exploration.state_view import SnapshotValidationError


def test_room_snapshot_copies_source_collections():
    exits = ["north", "east"]
    items = ["key"]

    snapshot = capture_room("pantry", exits, items)

    exits.append("south")
    items.append("lantern")

    assert snapshot == RoomSnapshot(
        room_id="pantry",
        visible_exits=("north", "east"),
        visible_items=("key",),
    )


def test_room_snapshot_is_frozen():
    snapshot = capture_room("pantry", [], [])

    with pytest.raises(FrozenInstanceError):
        snapshot.room_id = "vault"


def test_invalid_room_id_is_rejected():
    with pytest.raises(SnapshotValidationError):
        capture_room("", [], [])


def test_non_string_exit_is_rejected():
    with pytest.raises(SnapshotValidationError):
        capture_room("pantry", ["north", 42], [])


def test_non_string_item_is_rejected():
    with pytest.raises(SnapshotValidationError):
        capture_room("pantry", [], ["key", None])


def test_room_iteration_failure_is_normalized():
    from collections.abc import Sequence

    class BrokenSequence(Sequence):
        def __getitem__(self, index):
            raise RuntimeError("room data unavailable")

        def __len__(self):
            return 1

    with pytest.raises(SnapshotValidationError):
        capture_room("pantry", BrokenSequence(), [])
