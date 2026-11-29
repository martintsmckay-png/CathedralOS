from dataclasses import FrozenInstanceError

import pytest

from consumers.models import (
    DiagnosticsViewModel,
    ExplorerViewModel,
    InventoryViewModel,
    RoomViewModel,
)


def make_view():
    return ExplorerViewModel(
        room=RoomViewModel(
            room_id="kitchen",
            visible_exits=("north", "east"),
            visible_items=("lantern",),
        ),
        inventory=InventoryViewModel(items=("key", "map")),
        diagnostics=DiagnosticsViewModel(turn_count=12),
    )


def test_view_models_are_frozen():
    view = make_view()

    with pytest.raises(FrozenInstanceError):
        view.room = RoomViewModel("hall", (), ())

    with pytest.raises(FrozenInstanceError):
        view.room.room_id = "hall"

    with pytest.raises(FrozenInstanceError):
        view.inventory.items = ()


def test_view_model_sequences_are_immutable_tuples():
    view = make_view()

    assert isinstance(view.room.visible_exits, tuple)
    assert isinstance(view.room.visible_items, tuple)
    assert isinstance(view.inventory.items, tuple)

    with pytest.raises(TypeError):
        view.inventory.items[0] = "changed"


def test_room_view_model_detaches_mutable_inputs():
    exits = ["north"]
    items = ["lantern"]

    room = RoomViewModel("kitchen", exits, items)

    exits.append("south")
    items.append("torch")

    assert room.visible_exits == ("north",)
    assert room.visible_items == ("lantern",)


def test_inventory_view_model_detaches_mutable_input():
    items = ["key"]

    inventory = InventoryViewModel(items)

    items.append("map")

    assert inventory.items == ("key",)


@pytest.mark.parametrize(
    "factory",
    [
        lambda: RoomViewModel("kitchen", "north", ()),
        lambda: RoomViewModel("kitchen", (), b"north"),
        lambda: InventoryViewModel("key"),
    ],
)
def test_string_values_are_rejected_as_collections(factory):
    with pytest.raises(TypeError):
        factory()


@pytest.mark.parametrize(
    "factory",
    [
        lambda: RoomViewModel("kitchen", ("north", 42), ()),
        lambda: RoomViewModel("kitchen", (), ("lantern", None)),
        lambda: InventoryViewModel(["key", 42]),
    ],
)
def test_non_string_collection_elements_are_rejected(factory):
    with pytest.raises(TypeError):
        factory()


def test_combined_view_contains_expected_values():
    view = make_view()

    assert view.room.room_id == "kitchen"
    assert view.room.visible_exits == ("north", "east")
    assert view.room.visible_items == ("lantern",)
    assert view.inventory.items == ("key", "map")
    assert view.diagnostics.turn_count == 12
