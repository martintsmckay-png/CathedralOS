from .models import ExplorerViewModel


def _format_items(items: tuple[str, ...]) -> str:
    if not items:
        return "  (none)"
    return "\n".join(f"  - {item}" for item in items)


def format_explorer_view(view: ExplorerViewModel) -> str:
    """Render an explorer view model without accessing runtime state."""
    return "\n".join(
        [
            "EXPLORER VIEW",
            "",
            f"Location: {view.room.room_id}",
            "",
            "Visible Exits:",
            _format_items(view.room.visible_exits),
            "",
            "Visible Items:",
            _format_items(view.room.visible_items),
            "",
            "Inventory:",
            _format_items(view.inventory.items),
            "",
            "Diagnostics:",
            f"  Turn Count: {view.diagnostics.turn_count}",
            "",
            "Source: Explorer Integration Service",
            "Contract: Read-Only",
        ]
    )
