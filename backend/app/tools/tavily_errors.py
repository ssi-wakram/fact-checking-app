class TavilyError(Exception):
    def __init__(self, message: str, *, code: str = "TAVILY_ERROR") -> None:
        super().__init__(message)
        self.code = code


class TavilyConfigurationError(TavilyError):
    def __init__(self, message: str = "TAVILY_API_KEY is not set") -> None:
        super().__init__(message, code="TAVILY_NOT_CONFIGURED")


class TavilyRateLimitError(TavilyError):
    def __init__(self, message: str = "Tavily rate limit exceeded") -> None:
        super().__init__(message, code="TAVILY_RATE_LIMIT")


class TavilyBudgetExhaustedError(TavilyError):
    def __init__(self) -> None:
        super().__init__("Tavily call budget exhausted for this request", code="TAVILY_BUDGET")