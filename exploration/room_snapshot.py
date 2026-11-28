from .interfaces import RoomSnapshot
from .state_view import SnapshotValidationError, copy_strings


def capture_room(
    room_id: str,
    visible_exits,
    visible_items,
) -> RoomSnapshot:
    if not isinstance(room_id, str) or not room_id:
        raise SnapshotValidationError(
            "room_id must be non-empty"
        )

    exits = copy_strings(visible_exits, "visible_exits")
    items = copy_strings(visible_items, "visible_items")

    return RoomSnapshot(
        room_id=room_id,
        visible_exits=exits,
        visible_items=items,
    )
