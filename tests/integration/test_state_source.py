import pytest

from integration import (
    ReadOnlySnapshotProvider,
    SnapshotValidationError,
)


class FakeState:
    def __init__(self):
        self.current_room = "kitchen"
        self.inventory = ["key"]
        self.flags = {"door_open": False}
        self.turn_count = 3


def test_state_source_inventory_is_fresh():
    source = FakeState()
    provider = ReadOnlySnapshotProvider(state_source=source)

    first = provider.create_inventory_snapshot()
    source.inventory.append("lamp")
    second = provider.create_inventory_snapshot()

    assert first.items == ("key",)
    assert second.items == ("key", "lamp")


def test_state_source_diagnostics_is_fresh():
    source = FakeState()
    provider = ReadOnlySnapshotProvider(state_source=source)

    first = provider.create_diagnostics_snapshot()
    source.turn_count = 4
    second = provider.create_diagnostics_snapshot()

    assert first.turn_count == 3
    assert second.turn_count == 4


def test_state_property_failure_becomes_validation_error():
    class BrokenState(FakeState):
        @property
        def inventory(self):
            raise RuntimeError("inventory access failed")

        @inventory.setter
        def inventory(self, value):
            pass

    provider = ReadOnlySnapshotProvider(state_source=BrokenState())

    with pytest.raises(SnapshotValidationError):
        provider.create_inventory_snapshot()
