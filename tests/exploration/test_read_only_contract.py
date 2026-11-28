from exploration.diagnostics import describe_state
from exploration.inventory_snapshot import capture_inventory
from exploration.room_snapshot import capture_room
from exploration.state_view import capture_state


class MutableSource:
    def __init__(self):
        self.current_room = "pantry"
        self.inventory = ["key", "lantern"]
        self.flags = {"door_open": False}
        self.turn_count = 3


def test_capture_and_diagnostics_do_not_mutate_source():
    source = MutableSource()

    before = (
        source.current_room,
        list(source.inventory),
        dict(source.flags),
        source.turn_count,
    )

    snapshot = capture_state(source)
    describe_state(snapshot)

    after = (
        source.current_room,
        list(source.inventory),
        dict(source.flags),
        source.turn_count,
    )

    assert after == before


def test_room_and_inventory_capture_do_not_mutate_inputs():
    exits = ["north", "east"]
    visible_items = ["key"]
    inventory = ["key", "lantern"]

    before = (
        list(exits),
        list(visible_items),
        list(inventory),
    )

    capture_room("pantry", exits, visible_items)
    capture_inventory(inventory)

    after = (
        list(exits),
        list(visible_items),
        list(inventory),
    )

    assert after == before
