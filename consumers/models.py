from dataclasses import dataclass


def _immutable_strings(values: tuple[str, ...], field_name: str) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise TypeError(f"{field_name} must be a collection of strings")

    result = tuple(values)

    if any(not isinstance(value, str) for value in result):
        raise TypeError(f"{field_name} must contain only strings")

    return result


@dataclass(frozen=True, slots=True)
class RoomViewModel:
    room_id: str
    visible_exits: tuple[str, ...]
    visible_items: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "visible_exits",
            _immutable_strings(self.visible_exits, "visible_exits"),
        )
        object.__setattr__(
            self, "visible_items",
            _immutable_strings(self.visible_items, "visible_items"),
        )


@dataclass(frozen=True, slots=True)
class InventoryViewModel:
    items: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "items",
            _immutable_strings(self.items, "items"),
        )


@dataclass(frozen=True, slots=True)
class DiagnosticsViewModel:
    turn_count: int


@dataclass(frozen=True, slots=True)
class ExplorerViewModel:
    room: RoomViewModel
    inventory: InventoryViewModel
    diagnostics: DiagnosticsViewModel
