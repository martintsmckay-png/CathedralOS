from dataclasses import dataclass
from typing import Mapping, Protocol, Sequence


class ReadOnlyGameState(Protocol):
    @property
    def current_room(self) -> str:
        ...

    @property
    def inventory(self) -> Sequence[str]:
        ...

    @property
    def flags(self) -> Mapping[str, bool]:
        ...

    @property
    def turn_count(self) -> int:
        ...


@dataclass(frozen=True, slots=True)
class RoomSnapshot:
    room_id: str
    visible_exits: tuple[str, ...]
    visible_items: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class InventorySnapshot:
    items: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GameStateSnapshot:
    current_room: str
    inventory: tuple[str, ...]
    flags: tuple[tuple[str, bool], ...]
    turn_count: int
