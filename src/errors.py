class ApiError(Exception):
    """Rendered as {error:{code,message}} with the given HTTP status. Another service that does not answer is 503, never 502 or 504:
    Cloudflare puts its own page in place of those two, and the apps read them as "LARIS is not there"."""

    def __init__(self, status: int, code: str, message: str, **extra):
        super().__init__(message)
        self.status, self.code, self.message, self.extra = status, code, message, extra  # extra: more keys inside `error`
