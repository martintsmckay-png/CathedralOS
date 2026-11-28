from dataclasses import FrozenInstanceError

import pytest

from exploration.state_view import (
    SnapshotValidationError,
    capture_state,
)


class FakeState:
    def __init__(self):
        self.current_room = "pantry"
        self.inventory = ["key", "lantern"]
        self.flags = {"door_open": False}
        self.turn_count = 5


def test_snapshot_detaches_source_collections():
    source = FakeState()
    snapshot = capture_state(source)

    source.inventory.append("apple")
    source.flags["door_open"] = True

    assert snapshot.inventory == ("key", "lantern")
    assert snapshot.flags == (("door_open", False),)


def test_snapshot_is_frozen():
    snapshot = capture_state(FakeState())

    with pytest.raises(FrozenInstanceError):
        snapshot.current_room = "vault"


def test_snapshot_inventory_is_immutable():
    snapshot = capture_state(FakeState())

    with pytest.raises(AttributeError):
        snapshot.inventory.append("apple")


def test_invalid_turn_count_is_rejected():
    source = FakeState()
    source.turn_count = -1

    with pytest.raises(SnapshotValidationError):
        capture_state(source)


def test_non_boolean_flag_is_rejected():
    source = FakeState()
    source.flags = {"door_open": "yes"}

    with pytest.raises(SnapshotValidationError):
        capture_state(source)


def test_source_property_failure_is_normalized():
    class BrokenState:
        @property
        def current_room(self):
            raise RuntimeError("source unavailable")

        inventory = ["key"]
        flags = {}
        turn_count = 0

    with pytest.raises(SnapshotValidationError):
        capture_state(BrokenState())


def test_flag_order_is_deterministic():
    source = FakeState()
    source.flags = {"z": True, "a": False}

    snapshot = capture_state(source)

    assert snapshot.flags == (("a", False), ("z", True))


def test_mapping_iteration_failure_is_normalized():
    from collections.abc import Mapping

    class BrokenMapping(Mapping):
        def __getitem__(self, key):
            raise RuntimeError("mapping unavailable")

        def __iter__(self):
            raise RuntimeError("mapping unavailable")

        def __len__(self):
            return 1

    source = FakeState()
    source.flags = BrokenMapping()

    with pytest.raises(SnapshotValidationError):
        capture_state(source)


def test_inventory_iteration_failure_is_normalized():
    from collections.abc import Sequence

    class BrokenSequence(Sequence):
        def __getitem__(self, index):
            raise RuntimeError("inventory unavailable")

        def __len__(self):
            return 1

    source = FakeState()
    source.inventory = BrokenSequence()

    with pytest.raises(SnapshotValidationError):
        capture_state(source)
