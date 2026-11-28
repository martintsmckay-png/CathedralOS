from exploration.interfaces import InventorySnapshot, RoomSnapshot

from .contracts import (
    DiagnosticsSnapshot,
    ExplorerService as ExplorerServiceProtocol,
    SnapshotProvider,
)


class ReadOnlyExplorerService(ExplorerServiceProtocol):
    """Read-only service facade over an injected snapshot provider."""

    def __init__(self, provider: SnapshotProvider) -> None:
        self._provider = provider

    def room_snapshot(self) -> RoomSnapshot:
        return self._provider.create_room_snapshot()

    def inventory_snapshot(self) -> InventorySnapshot:
        return self._provider.create_inventory_snapshot()

    def diagnostics_snapshot(self) -> DiagnosticsSnapshot:
        return self._provider.create_diagnostics_snapshot()
