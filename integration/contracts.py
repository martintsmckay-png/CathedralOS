from dataclasses import dataclass
from typing import Protocol

from exploration.interfaces import InventorySnapshot, RoomSnapshot



@dataclass(frozen=True, slots=True)
class DiagnosticsSnapshot:
    turn_count: int


class ExplorerService(Protocol):
    def room_snapshot(self) -> RoomSnapshot:
        ...

    def inventory_snapshot(self) -> InventorySnapshot:
        ...

    def diagnostics_snapshot(self) -> DiagnosticsSnapshot:
        ...


class SnapshotProvider(Protocol):
    def create_room_snapshot(self) -> RoomSnapshot:
        ...

    def create_inventory_snapshot(self) -> InventorySnapshot:
        ...

    def create_diagnostics_snapshot(self) -> DiagnosticsSnapshot:
        ...
