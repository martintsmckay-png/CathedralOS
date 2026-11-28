from exploration.diagnostics import describe_state
from exploration.interfaces import GameStateSnapshot


def test_diagnostics_describe_snapshot():
    snapshot = GameStateSnapshot(
        current_room="pantry",
        inventory=("key", "lantern"),
        flags=(("door_open", True), ("gate_open", False)),
        turn_count=7,
    )

    result = describe_state(snapshot)

    assert result == {
        "current_room": "pantry",
        "inventory_count": 2,
        "inventory_items": ("key", "lantern"),
        "enabled_flags": ("door_open",),
        "turn_count": 7,
    }


def test_diagnostics_do_not_modify_snapshot():
    snapshot = GameStateSnapshot(
        current_room="pantry",
        inventory=("key",),
        flags=(("door_open", False),),
        turn_count=1,
    )

    before = (
        snapshot.current_room,
        snapshot.inventory,
        snapshot.flags,
        snapshot.turn_count,
    )

    describe_state(snapshot)

    after = (
        snapshot.current_room,
        snapshot.inventory,
        snapshot.flags,
        snapshot.turn_count,
    )

    assert after == before
