"""What a service reports when it cannot do what was asked. Each error carries the message the
user sees; main.py answers it with the status below and {"detail": message}."""


class ServiceError(Exception):
    status = 500

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class Invalid(ServiceError):
    """The request is well-formed but asks for something that cannot be done."""

    status = 422


class NotFound(ServiceError):
    """It does not exist, or the user may not know that it does."""

    status = 404


class Forbidden(ServiceError):
    """The user may see it but not do this."""

    status = 403


class Conflict(ServiceError):
    """It changed since the user loaded it."""

    status = 409


class Unavailable(ServiceError):
    """Something it needs (the corpus, the sign reader) is not available on this server."""

    status = 503
