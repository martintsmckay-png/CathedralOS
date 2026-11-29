from integration import ExplorerService

from .models import (
    DiagnosticsViewModel,
    ExplorerViewModel,
    InventoryViewModel,
    RoomViewModel,
)


class ExplorerPresenter:
    """Translate read-only integration snapshots into consumer view models."""

    def __init__(self, service: ExplorerService) -> None:
        self._service = service

    def build_view(self) -> ExplorerViewModel:
        room_snapshot = self._service.room_snapshot()
        inventory_snapshot = self._service.inventory_snapshot()
        diagnostics_snapshot = self._service.diagnostics_snapshot()

        return ExplorerViewModel(
            room=RoomViewModel(
                room_id=room_snapshot.room_id,
                visible_exits=tuple(room_snapshot.visible_exits),
                visible_items=tuple(room_snapshot.visible_items),
            ),
            inventory=InventoryViewModel(
                items=tuple(inventory_snapshot.items),
            ),
            diagnostics=DiagnosticsViewModel(
                turn_count=diagnostics_snapshot.turn_count,
            ),
        )
