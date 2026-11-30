
class SentinelOpsException(Exception):
    """Base exception for SentinelOps."""
    pass


class ConfigurationError(SentinelOpsException):
    """Raised when application configuration is invalid."""
    pass


class IncidentNotFoundError(SentinelOpsException):
    """Raised when an incident cannot be found."""
    pass


class RemediationError(SentinelOpsException):
    """Raised when a remediation action fails."""
    pass


class ApprovalError(SentinelOpsException):
    """Raised when an approval operation fails."""
    pass


class RecoveryError(SentinelOpsException):
    """Raised when recovery verification fails."""
    pass
