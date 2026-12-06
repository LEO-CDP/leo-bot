class TenantKnowledgeError(RuntimeError):
    """Base exception for tenant knowledge operations."""


class TenantKnowledgeNotFoundError(TenantKnowledgeError):
    """The requested tenant-owned resource does not exist."""


class TenantKnowledgeConflictError(TenantKnowledgeError):
    """The request conflicts with current persisted state."""


class TenantKnowledgeValidationError(TenantKnowledgeError):
    """The request is outside the tenant knowledge contract."""


class TenantKnowledgeUnavailableError(TenantKnowledgeError):
    """The tenant knowledge retrieval or generation provider is unavailable."""
