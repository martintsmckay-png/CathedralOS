from collections.abc import Callable
from typing import Any

from exploration.interfaces import InventorySnapshot, ReadOnlyGameState, RoomSnapshot
from exploration.inventory_snapshot import capture_inventory
from exploration.room_snapshot import capture_room
from exploration.state_view import (
    SnapshotValidationError as ExplorationSnapshotValidationError,
    capture_state,
)

from .contracts import DiagnosticsSnapshot, SnapshotProvider
from .exceptions import (
    ContractViolationError,
    SnapshotUnavailableError,
    SnapshotValidationError,
)


class ReadOnlySnapshotProvider(SnapshotProvider):
    """Read-only snapshot provider backed by injected sources or callables."""

    def __init__(
        self,
        *,
        state_source: ReadOnlyGameState | None = None,
        room_source: Callable[[], tuple[str, Any, Any]] | None = None,
        inventory_source: Callable[[], Any] | None = None,
        turn_source: Callable[[], int] | None = None,
    ) -> None:
        self._state_source = state_source
        self._room_source = room_source
        self._inventory_source = inventory_source
        self._turn_source = turn_source

    @staticmethod
    def _translate_validation_error(exc: Exception) -> None:
        if isinstance(exc, ExplorationSnapshotValidationError):
            raise SnapshotValidationError(str(exc)) from exc
        raise exc

    def create_room_snapshot(self) -> RoomSnapshot:
        if self._room_source is None:
            raise SnapshotUnavailableError("no room source configured")

        raw_room = self._room_source()

        if not isinstance(raw_room, tuple) or len(raw_room) != 3:
            raise ContractViolationError(
                "room_source must return "
                "(room_id, visible_exits, visible_items)"
            )

        room_id, visible_exits, visible_items = raw_room

        try:
            return capture_room(room_id, visible_exits, visible_items)
        except ExplorationSnapshotValidationError as exc:
            self._translate_validation_error(exc)

    def create_inventory_snapshot(self) -> InventorySnapshot:
        if self._inventory_source is not None:
            raw_items = self._inventory_source()
        elif self._state_source is not None:
            try:
                state = capture_state(self._state_source)
            except ExplorationSnapshotValidationError as exc:
                self._translate_validation_error(exc)
            raw_items = state.inventory
        else:
            raise SnapshotUnavailableError("no inventory source configured")

        try:
            return capture_inventory(raw_items)
        except ExplorationSnapshotValidationError as exc:
            self._translate_validation_error(exc)

    def create_diagnostics_snapshot(self) -> DiagnosticsSnapshot:
        if self._turn_source is not None:
            turn = self._turn_source()
        elif self._state_source is not None:
            try:
                state = capture_state(self._state_source)
            except ExplorationSnapshotValidationError as exc:
                self._translate_validation_error(exc)
            turn = state.turn_count
        else:
            raise SnapshotUnavailableError("no diagnostics source configured")

        if type(turn) is not int or turn < 0:
            raise SnapshotValidationError(
                "turn source must return a non-negative integer"
            )

        return DiagnosticsSnapshot(turn_count=turn)
