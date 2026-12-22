class OpenCodeError(Exception):
    """Base error safe to show in the local dashboard."""


class OpenCodeConfigurationError(OpenCodeError):
    pass


class OpenCodeAuthenticationError(OpenCodeError):
    pass


class OpenCodeRateLimitError(OpenCodeError):
    pass


class OpenCodeRequestError(OpenCodeError):
    pass


class OpenCodeResponseError(OpenCodeError):
    pass
