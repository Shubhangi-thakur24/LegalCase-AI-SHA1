"""Document intelligence exceptions.

The errors that describe a document that cannot be read derive from
``ValueError``, so the request layer keeps reporting them as a document
that could not be processed rather than as a server fault.
"""


class DocumentIntelligenceError(Exception):
    """Base exception for document intelligence operations."""


class UnsupportedDocumentError(DocumentIntelligenceError, ValueError):
    """Raised when document type/format is not supported."""


class DocumentValidationError(DocumentIntelligenceError, ValueError):
    """Raised when document validation fails."""


class OCRProcessingError(DocumentIntelligenceError, RuntimeError):
    """Raised when OCR processing fails."""


class ExtractionError(DocumentIntelligenceError, ValueError):
    """Raised when text extraction fails."""


class InferenceClientError(DocumentIntelligenceError, RuntimeError):
    """Raised when inference client fails."""


__all__ = [
    "DocumentIntelligenceError",
    "DocumentValidationError",
    "ExtractionError",
    "InferenceClientError",
    "OCRProcessingError",
    "UnsupportedDocumentError",
]