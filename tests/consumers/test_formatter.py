from consumers.formatter import format_explorer_view
from consumers.models import (
    DiagnosticsViewModel,
    ExplorerViewModel,
    InventoryViewModel,
    RoomViewModel,
)


def make_view(exits=("north", "east"), visible=("lantern",), items=("key", "map")):
    return ExplorerViewModel(
        room=RoomViewModel(
            room_id="kitchen",
            visible_exits=exits,
            visible_items=visible,
        ),
        inventory=InventoryViewModel(items=items),
        diagnostics=DiagnosticsViewModel(turn_count=12),
    )


def test_formatter_renders_all_snapshot_fields():
    output = format_explorer_view(make_view())

    assert "Location: kitchen" in output
    assert "Visible Exits:" in output
    assert "  - north" in output
    assert "  - east" in output
    assert "Visible Items:" in output
    assert "  - lantern" in output
    assert "Inventory:" in output
    assert "  - key" in output
    assert "  - map" in output
    assert "Turn Count: 12" in output
    assert "Source: Explorer Integration Service" in output
    assert "Contract: Read-Only" in output


def test_formatter_displays_none_for_empty_collections():
    output = format_explorer_view(make_view(exits=(), visible=(), items=()))

    assert output.count("(none)") == 3


def test_formatter_does_not_mutate_view_model():
    view = make_view()

    format_explorer_view(view)

    assert view.room.visible_exits == ("north", "east")
    assert view.room.visible_items == ("lantern",)
    assert view.inventory.items == ("key", "map")
    assert view.diagnostics.turn_count == 12
