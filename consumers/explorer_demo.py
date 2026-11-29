from integration import ExplorerService

from .formatter import format_explorer_view
from .presenter import ExplorerPresenter


def build_explorer_demo(service: ExplorerService) -> str:
    """Build a read-only demonstration from an injected ExplorerService."""
    presenter = ExplorerPresenter(service)
    view = presenter.build_view()
    return format_explorer_view(view)
