"""Exceptions for legal research module."""


class LegalResearchError(Exception):
    """Base exception for legal research operations."""


class QueryValidationError(LegalResearchError):
    """Raised when query validation fails."""


class RetrievalError(LegalResearchError):
    """Raised when retrieval fails."""


class CitationError(LegalResearchError):
    """Raised when citation verification fails."""
