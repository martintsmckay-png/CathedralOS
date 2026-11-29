from unittest.mock import Mock, call

import pytest

from consumers import build_explorer_demo
from exploration.interfaces import InventorySnapshot, RoomSnapshot
from integration import DiagnosticsSnapshot


def make_service():
    service = Mock()
    service.room_snapshot.return_value = RoomSnapshot(
        room_id="kitchen",
        visible_exits=("north", "east"),
        visible_items=("lantern", "bread"),
    )
    service.inventory_snapshot.return_value = InventorySnapshot(
        items=("key", "map"),
    )
    service.diagnostics_snapshot.return_value = DiagnosticsSnapshot(
        turn_count=21,
    )
    return service


def test_demo_renders_read_only_explorer_output():
    service = make_service()

    output = build_explorer_demo(service)

    assert "Location: kitchen" in output
    assert "  - north" in output
    assert "  - east" in output
    assert "  - lantern" in output
    assert "  - bread" in output
    assert "  - key" in output
    assert "  - map" in output
    assert "Turn Count: 21" in output
    assert "Source: Explorer Integration Service" in output
    assert "Contract: Read-Only" in output


def test_demo_requests_only_the_three_read_operations():
    service = make_service()

    build_explorer_demo(service)

    assert service.method_calls == [
        call.room_snapshot(),
        call.inventory_snapshot(),
        call.diagnostics_snapshot(),
    ]


def test_demo_propagates_integration_failure():
    service = make_service()
    error = RuntimeError("inventory unavailable")
    service.inventory_snapshot.side_effect = error

    with pytest.raises(RuntimeError) as caught:
        build_explorer_demo(service)

    assert caught.value is error
    service.diagnostics_snapshot.assert_not_called()
