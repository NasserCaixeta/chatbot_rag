class IdempotencyConflict(Exception):
    """The same idempotency key was used for a different request."""


class InvalidIdempotencyKey(Exception):
    """The provided key cannot be used as an idempotency key."""

