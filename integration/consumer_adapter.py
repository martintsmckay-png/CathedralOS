from exploration.interfaces import InventorySnapshot, RoomSnapshot

from .contracts import DiagnosticsSnapshot, ExplorerService


class ReadOnlyConsumerAdapter:
    """Read-only consumer interface over an injected explorer service."""

    def __init__(self, service: ExplorerService) -> None:
        self._service = service

    def room_snapshot(self) -> RoomSnapshot:
        return self._service.room_snapshot()

    def inventory_snapshot(self) -> InventorySnapshot:
        return self._service.inventory_snapshot()

    def diagnostics_snapshot(self) -> DiagnosticsSnapshot:
        return self._service.diagnostics_snapshot()
