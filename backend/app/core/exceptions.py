"""Unified exception hierarchy for AI DJ STUDIO backend."""


class StudioError(Exception):
    """Base application error."""

    def __init__(self, message: str, status_code: int = 500, retryable: bool = False):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retryable = retryable


class ValidationError(StudioError):
    def __init__(self, message: str):
        super().__init__(message, status_code=400, retryable=False)


class DatabaseError(StudioError):
    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message, status_code=503, retryable=retryable)


class StorageError(StudioError):
    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message, status_code=502, retryable=retryable)


class ProcessingError(StudioError):
    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message, status_code=500, retryable=retryable)


class WorkerError(StudioError):
    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message, status_code=500, retryable=retryable)


class ExternalAPIError(StudioError):
    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message, status_code=502, retryable=retryable)
