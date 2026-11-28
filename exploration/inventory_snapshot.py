from .interfaces import InventorySnapshot
from .state_view import SnapshotValidationError, copy_strings


def capture_inventory(items) -> InventorySnapshot:
    copied_items = copy_strings(items, "inventory")

    return InventorySnapshot(items=copied_items)
