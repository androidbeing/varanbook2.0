"""errors.py – Refusals that an app can recognise."""

from typing import Any

from fastapi import HTTPException


class Refusal(HTTPException):
    """
    An error whose fixed `code` is sent beside the text.

    Apps show their own wording for a code they know, and the text otherwise.
    `details` are sent too, for what that wording has to name.
    """

    def __init__(
        self, status_code: int, code: str, detail: str, **details: Any
    ) -> None:
        super().__init__(status_code=status_code, detail=detail)
        self.code = code
        self.details = details
