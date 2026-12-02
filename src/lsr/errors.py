"""Public, safe-to-display runtime errors. External exceptions are never logged verbatim."""


class LSRError(Exception):
    code = "runtime_error"


class ValidationError(LSRError):
    code = "invalid_arguments"


class PermissionDenied(LSRError):
    code = "permission_denied"


class NotFound(LSRError):
    code = "not_found"


class Conflict(LSRError):
    code = "conflict"


class BudgetExceeded(LSRError):
    code = "budget_exhausted"


class ContextOverflow(LSRError):
    code = "context_overflow"


class InvalidOutput(LSRError):
    code = "invalid_output"


class Deadlock(LSRError):
    code = "deadlock"


class UncertainSideEffect(LSRError):
    code = "uncertain_side_effect"


class ProviderError(LSRError):
    code = "provider_error"

    def __init__(
        self, message: str, *, status_code: int | None = None, provider_code: str | None = None
    ):
        super().__init__(message)
        self.status_code = status_code
        self.provider_code = provider_code
