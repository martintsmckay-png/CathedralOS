from .interfaces import GameStateSnapshot


def describe_state(snapshot: GameStateSnapshot) -> dict[str, object]:
    return {
        "current_room": snapshot.current_room,
        "inventory_count": len(snapshot.inventory),
        "inventory_items": snapshot.inventory,
        "enabled_flags": tuple(
            key for key, enabled in snapshot.flags if enabled
        ),
        "turn_count": snapshot.turn_count,
    }
