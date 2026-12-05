"""Base classes for the failures services report.

Services raise these (or subclasses) and never deal with HTTP. app/error_handlers.py maps each
category to a status code in one place.
"""


class DomainError(Exception):
    """A request that cannot be carried out. The message is safe to show to the client."""


class NotFoundError(DomainError):
    pass


class ForbiddenError(DomainError):
    pass


class InvalidRequestError(DomainError):
    """The request is well formed but does not apply to the resource it targets."""


class ConflictError(DomainError):
    """The request is well formed but breaks a business rule in the current state."""
