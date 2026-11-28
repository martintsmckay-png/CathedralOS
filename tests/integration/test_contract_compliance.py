from dataclasses import FrozenInstanceError

import pytest

from integration import (
    ReadOnlyConsumerAdapter,
    ReadOnlyExplorerService,
    ReadOnlySnapshotProvider,
)


class FakeState:
    def __init__(self):
        self.current_room = "kitchen"
        self.inventory = ["key", "lamp"]
        self.flags = {"door_open": False}
        self.turn_count = 7


def public_methods(instance):
    return {
        name
        for name in dir(type(instance))
        if not name.startswith("_")
        and callable(getattr(type(instance), name))
    }


def test_consumer_can_retrieve_all_snapshots_end_to_end():
    source = FakeState()
    provider = ReadOnlySnapshotProvider(
        state_source=source,
        room_source=lambda: ("kitchen", ["north"], ["table"]),
    )
    service = ReadOnlyExplorerService(provider)
    consumer = ReadOnlyConsumerAdapter(service)

    room = consumer.room_snapshot()
    inventory = consumer.inventory_snapshot()
    diagnostics = consumer.diagnostics_snapshot()

    assert room.room_id == "kitchen"
    assert room.visible_exits == ("north",)
    assert room.visible_items == ("table",)
    assert inventory.items == ("key", "lamp")
    assert diagnostics.turn_count == 7


def test_consumer_facing_api_exposes_only_snapshot_requests():
    consumer = ReadOnlyConsumerAdapter(
        ReadOnlyExplorerService(
            ReadOnlySnapshotProvider(
                state_source=FakeState(),
                room_source=lambda: ("kitchen", [], []),
            )
        )
    )

    assert public_methods(consumer) == {
        "room_snapshot",
        "inventory_snapshot",
        "diagnostics_snapshot",
    }


def test_service_facing_api_exposes_only_snapshot_requests():
    service = ReadOnlyExplorerService(
        ReadOnlySnapshotProvider(
            state_source=FakeState(),
            room_source=lambda: ("kitchen", [], []),
        )
    )

    assert public_methods(service) == {
        "room_snapshot",
        "inventory_snapshot",
        "diagnostics_snapshot",
    }


def test_consumer_snapshots_are_immutable():
    consumer = ReadOnlyConsumerAdapter(
        ReadOnlyExplorerService(
            ReadOnlySnapshotProvider(
                state_source=FakeState(),
                room_source=lambda: ("kitchen", [], []),
            )
        )
    )

    inventory = consumer.inventory_snapshot()

    with pytest.raises(FrozenInstanceError):
        inventory.items = ("changed",)


def test_end_to_end_capture_does_not_mutate_source():
    source = FakeState()
    original = (
        source.current_room,
        list(source.inventory),
        dict(source.flags),
        source.turn_count,
    )

    consumer = ReadOnlyConsumerAdapter(
        ReadOnlyExplorerService(
            ReadOnlySnapshotProvider(
                state_source=source,
                room_source=lambda: ("kitchen", ["north"], ["table"]),
            )
        )
    )

    consumer.room_snapshot()
    consumer.inventory_snapshot()
    consumer.diagnostics_snapshot()

    assert (
        source.current_room,
        source.inventory,
        source.flags,
        source.turn_count,
    ) == original
