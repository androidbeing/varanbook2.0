"""
stores/base.py – Rules shared by every store, whichever database is behind it.
"""

import uuid
from dataclasses import dataclass


class NotUnique(Exception):
    """
    A value that must be unique is already in use.

    Everything the request had saved so far has been undone, or, inside
    `uow.savepoint()`, everything since it began.
    """


class NotStorable(ValueError):
    """A value is too long, or has characters that the database cannot keep."""

    def __init__(self, field: str, reason: str) -> None:
        super().__init__(f"{field}: {reason}")


class Unavailable(Exception):
    """The database cannot answer now. Trying again later may work."""


class OutsideScope(Exception):
    """The code asked for more than its scope allows. This is always a bug."""


@dataclass(frozen=True)
class Scope:
    """
    Which centre's records a store may touch.

    Every store is created with one, so a call cannot forget to name a centre.
    Create it with `Scope.centre(id)` or `Scope.all_centres()`.
    """

    centre_id: uuid.UUID | None
    everything: bool = False

    def __post_init__(self) -> None:
        # A missing centre must never turn into access to all of them.
        if (self.centre_id is None) != self.everything:
            raise OutsideScope("Name one centre, or choose all centres openly.")

    @classmethod
    def centre(cls, centre_id: uuid.UUID) -> "Scope":
        return cls(centre_id)

    @classmethod
    def all_centres(cls) -> "Scope":
        """For the platform admin, public pages, sign-in and background jobs."""
        return cls(None, everything=True)

    def allows(self, centre_id: uuid.UUID | None) -> bool:
        return self.everything or centre_id == self.centre_id

    def one_centre(self) -> uuid.UUID:
        """Return the centre, for work that makes no sense across all of them."""
        if self.centre_id is None:
            raise OutsideScope("This needs Scope.centre().")
        return self.centre_id

    def require(self, centre_id: uuid.UUID | None) -> None:
        """Refuse to write a record that belongs to another centre."""
        if not self.allows(centre_id):
            raise OutsideScope(f"Centre {centre_id} is outside this scope.")

    def require_all_centres(self) -> None:
        if not self.everything:
            raise OutsideScope("This needs Scope.all_centres().")
