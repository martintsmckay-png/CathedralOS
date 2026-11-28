from collections.abc import Mapping, Sequence

from .interfaces import GameStateSnapshot, ReadOnlyGameState


class SnapshotValidationError(ValueError):
    pass


def copy_strings(value, field: str) -> tuple[str, ...]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise SnapshotValidationError(
            f"{field} must be a sequence of strings"
        )

    try:
        result = tuple(value)
    except Exception as exc:
        raise SnapshotValidationError(
            f"unable to read {field}"
        ) from exc

    if any(not isinstance(item, str) for item in result):
        raise SnapshotValidationError(
            f"{field} contains a non-string value"
        )

    return result


def copy_flags(value) -> tuple[tuple[str, bool], ...]:
    if not isinstance(value, Mapping):
        raise SnapshotValidationError("flags must be a mapping")

    try:
        items = tuple(value.items())
    except Exception as exc:
        raise SnapshotValidationError(
            "unable to read source flags"
        ) from exc

    flags = []

    for key, flag in items:
        if not isinstance(key, str) or type(flag) is not bool:
            raise SnapshotValidationError(
                "flags must contain string keys and boolean values"
            )
        flags.append((key, flag))

    return tuple(sorted(flags))


def capture_state(
    source: ReadOnlyGameState,
) -> GameStateSnapshot:
    try:
        room = source.current_room
        inventory = copy_strings(source.inventory, "inventory")
        raw_flags = source.flags
        turn = source.turn_count
    except SnapshotValidationError:
        raise
    except Exception as exc:
        raise SnapshotValidationError(
            "unable to read source state"
        ) from exc

    if not isinstance(room, str) or not room:
        raise SnapshotValidationError(
            "current_room must be non-empty"
        )

    flags = copy_flags(raw_flags)

    if type(turn) is not int or turn < 0:
        raise SnapshotValidationError(
            "turn_count must be a non-negative integer"
        )

    return GameStateSnapshot(
        current_room=room,
        inventory=inventory,
        flags=flags,
        turn_count=turn,
    )
