class IntegrationError(Exception):
    """Base exception for read-only integration boundary failures."""


class SnapshotUnavailableError(IntegrationError):
    """Raised when an injected read-only source cannot provide snapshot data."""


class SnapshotValidationError(IntegrationError):
    """Raised when snapshot data or inputs fail schema or type validation."""


class ContractViolationError(IntegrationError):
    """Raised when an integration boundary or read-only invariant is breached."""
