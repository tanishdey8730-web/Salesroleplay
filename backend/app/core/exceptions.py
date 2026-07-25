"""Custom application exceptions mapped to HTTP responses."""


class AppError(Exception):
    """Base application error."""

    def __init__(self, message: str, code: str = "app_error", status_code: int = 400):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str, code: str = "not_found"):
        super().__init__(message, code=code, status_code=404)


class ValidationAppError(AppError):
    def __init__(self, message: str, code: str = "validation_error"):
        super().__init__(message, code=code, status_code=400)


class LLMError(AppError):
    def __init__(self, message: str, code: str = "llm_error", status_code: int = 502):
        super().__init__(message, code=code, status_code=status_code)


class ConfigError(AppError):
    def __init__(self, message: str, code: str = "config_error"):
        super().__init__(message, code=code, status_code=503)
