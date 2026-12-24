"""Domain errors mapped to HTTP responses at the API boundary."""


class DomainError(Exception):
    status_code = 400


class AuthenticationError(DomainError):
    status_code = 401


class AuthorizationError(DomainError):
    status_code = 403


class ValidationError(DomainError):
    status_code = 422


class NotFoundError(DomainError):
    status_code = 404


class ModelUnavailableError(DomainError):
    status_code = 503
