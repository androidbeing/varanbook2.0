"""services/member_file.py – Reads a centre's list of members, saved as CSV."""

import csv
import io
import re
from dataclasses import dataclass
from typing import Literal

from pydantic import validate_email
from pydantic_core import PydanticCustomError

from app.errors import Refusal
from app.models.profile import Gender

MOST_ROWS = 1000

Problem = Literal[
    "name_missing",
    "contact_missing",
    "phone_wrong",
    "email_wrong",
    "gender_wrong",
    "repeated",
]

# The columns, as our own file names them and as centres often do.
_COLUMNS = {
    "full_name": ("full_name", "full name", "name", "பெயர்"),
    "email": ("email", "e-mail", "email address", "மின்னஞ்சல்"),
    "phone": ("phone", "mobile", "mobile number", "phone number", "கைபேசி"),
    "gender": ("gender", "sex", "பாலினம்"),
}
_GENDERS = {g.value: g for g in Gender} | {
    "m": Gender.MALE,
    "f": Gender.FEMALE,
    "ஆண்": Gender.MALE,
    "பெண்": Gender.FEMALE,
}


@dataclass
class ListedMember:
    # The row in the spreadsheet, where the headings are row 1.
    row: int
    full_name: str
    email: str | None
    phone: str | None
    # As typed if it is wrong.
    gender: str | None
    problem: Problem | None = None


def to_phone(typed: str) -> str | None:
    """The number with its country, or None. Ten digits are taken as Indian."""
    digits = re.sub(r"[\s\-().]", "", typed)
    if re.fullmatch(r"(\+?91|0)?[6-9]\d{9}", digits):
        return f"+91{digits[-10:]}"
    return digits if re.fullmatch(r"\+[1-9]\d{6,14}", digits) else None


def read_member_file(raw: bytes) -> list[ListedMember]:
    """Return the rows that are not empty, each with its first problem, if any."""
    try:
        text = raw.decode("utf-8-sig")  # Excel puts a mark in front
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    first_line = text.split("\n", 1)[0]
    # Excel separates by the character that the computer's region uses.
    separator = max(",;\t", key=first_line.count)
    lines = csv.reader(io.StringIO(text, newline=""), delimiter=separator)
    headings = [heading.strip().lower() for heading in next(lines, [])]
    places = {
        name: headings.index(known)
        for name, spellings in _COLUMNS.items()
        for known in spellings[::-1]
        if known in headings
    }
    if "full_name" not in places or not places.keys() & {"email", "phone"}:
        raise Refusal(
            422,
            "columns_missing",
            "The first row must name the columns: full_name, phone, email, gender.",
        )

    members: list[ListedMember] = []
    seen: set[str] = set()
    for row, cells in enumerate(lines, start=2):
        if not any(cell.strip() for cell in cells):
            continue
        typed = {
            name: cells[place].strip() if place < len(cells) else ""
            for name, place in places.items()
        }
        member = _read(row, typed)
        contacts = {c for c in (member.email, member.phone) if c}
        if member.problem is None:
            if contacts & seen:
                member.problem = "repeated"
            seen |= contacts
        members.append(member)
        if len(members) > MOST_ROWS:
            raise Refusal(
                422,
                "too_many_rows",
                f"A file may have {MOST_ROWS} members at most.",
                most=MOST_ROWS,
            )
    if not members:
        raise Refusal(422, "no_rows", "The file has no members below its first row.")
    return members


def _read(row: int, typed: dict[str, str]) -> ListedMember:
    name = typed["full_name"]
    email = typed.get("email", "").lower()
    phone = typed.get("phone", "")
    number = to_phone(phone)
    gender = typed.get("gender", "")
    known_gender = _GENDERS.get(gender.lower())

    problem: Problem | None = None
    if not 2 <= len(name) <= 200:
        problem = "name_missing"
    elif not email and not phone:
        problem = "contact_missing"
    elif phone and not number:
        problem = "phone_wrong"
    elif email and not _is_email(email):
        problem = "email_wrong"
    elif gender and not known_gender:
        problem = "gender_wrong"
    return ListedMember(
        row=row,
        full_name=name,
        email=email or None,
        phone=number or phone or None,
        gender=known_gender.value if known_gender else gender or None,
        problem=problem,
    )


def _is_email(typed: str) -> bool:
    try:
        return validate_email(typed)[1] == typed
    except PydanticCustomError:
        return False
