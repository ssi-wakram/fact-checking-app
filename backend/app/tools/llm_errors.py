from typing import Optional


class LLMError(Exception):
    def __init__(
        self,
        message: str,
        *,
        code: str = "LLM_ERROR",
        recoverable: bool = True,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.recoverable = recoverable


class LLMConfigurationError(LLMError):
    def __init__(self, message: str = "LiteLLM is not fully configured") -> None:
        super().__init__(message, code="LLM_NOT_CONFIGURED", recoverable=False)


class LLMResponseError(LLMError):
    def __init__(self, message: str, *, code: str = "LLM_INVALID_RESPONSE") -> None:
        super().__init__(message, code=code, recoverable=True)


class LLMTimeoutError(LLMError):
    def __init__(self, message: str = "LiteLLM request timed out") -> None:
        super().__init__(message, code="LLM_TIMEOUT", recoverable=True)


def map_openai_exception(exc: Exception) -> LLMError:
    import openai

    if isinstance(exc, openai.APITimeoutError):
        return LLMTimeoutError(str(exc))
    if isinstance(exc, openai.AuthenticationError):
        return LLMConfigurationError("LiteLLM authentication failed")
    if isinstance(exc, openai.RateLimitError):
        return LLMError(str(exc), code="LLM_RATE_LIMIT", recoverable=True)
    if isinstance(exc, openai.APIStatusError):
        return LLMError(
            f"LiteLLM gateway error: {exc.status_code}",
            code="LLM_GATEWAY_ERROR",
            recoverable=exc.status_code >= 500,
        )
    return LLMError(str(exc))