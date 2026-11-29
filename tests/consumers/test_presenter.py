from unittest.mock import Mock, call

import pytest

from consumers.models import ExplorerViewModel
from consumers.presenter import ExplorerPresenter
from exploration.interfaces import InventorySnapshot, RoomSnapshot
from integration import DiagnosticsSnapshot


def make_service():
    service = Mock()
    service.room_snapshot.return_value = RoomSnapshot(
        room_id="kitchen",
        visible_exits=("north", "east"),
        visible_items=("lantern",),
    )
    service.inventory_snapshot.return_value = InventorySnapshot(
        items=("key", "map"),
    )
    service.diagnostics_snapshot.return_value = DiagnosticsSnapshot(
        turn_count=12,
    )
    return service


def test_presenter_requests_each_snapshot_once_in_order():
    service = make_service()

    ExplorerPresenter(service).build_view()

    assert service.method_calls == [
        call.room_snapshot(),
        call.inventory_snapshot(),
        call.diagnostics_snapshot(),
    ]


def test_presenter_translates_snapshot_values():
    view = ExplorerPresenter(make_service()).build_view()

    assert isinstance(view, ExplorerViewModel)
    assert view.room.room_id == "kitchen"
    assert view.room.visible_exits == ("north", "east")
    assert view.room.visible_items == ("lantern",)
    assert view.inventory.items == ("key", "map")
    assert view.diagnostics.turn_count == 12


def test_presenter_returns_detached_tuple_collections():
    service = make_service()
    view = ExplorerPresenter(service).build_view()

    assert view.room.visible_exits == ("north", "east")
    assert view.inventory.items == ("key", "map")

    service.room_snapshot.return_value = RoomSnapshot(
        room_id="hall",
        visible_exits=("west",),
        visible_items=(),
    )
    service.inventory_snapshot.return_value = InventorySnapshot(
        items=("changed",),
    )

    assert view.room.room_id == "kitchen"
    assert view.room.visible_exits == ("north", "east")
    assert view.inventory.items == ("key", "map")


def test_presenter_propagates_service_errors_unchanged():
    service = make_service()
    error = RuntimeError("snapshot unavailable")
    service.room_snapshot.side_effect = error

    with pytest.raises(RuntimeError) as caught:
        ExplorerPresenter(service).build_view()

    assert caught.value is error
    service.inventory_snapshot.assert_not_called()
    service.diagnostics_snapshot.assert_not_called()
