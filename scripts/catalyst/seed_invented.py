"""
Fill the test project with invented members, for the speed test.

Zoho counts every row against the 5,000 that may be added in a month for free,
in all projects together, and a member takes two. So this needs a payment method.

They all belong to one invented centre, have addresses at @example.com and cannot
sign in. Running it again adds only what is missing:

    DATA_BACKEND=zoho python -m scripts.catalyst.seed_invented
    DATA_BACKEND=zoho python -m scripts.catalyst.seed_invented --remove
"""

import argparse
import asyncio
import random
import sys
import uuid
from datetime import date, timedelta
from typing import Any

from app.database import Base
from app.models.profile import Gender, Profile, ProfileStatus
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.stores import get_client
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.dependants import delete_with_dependants
from app.stores.zoho.profiles import copies_of
from app.stores.zoho.table import UndoLog, ZohoTable
from scripts.catalyst.common import prepare

SLUG = "invented-centre"
# A development project holds 5,000 rows in a table. The rest is for check_app.py.
MEMBERS = 4_900
VIEWERS = 20  # the members who browse in load_test.py
_ROWS_IN_ONE_CALL = 200

_NAMES = ["Anu", "Banu", "Chitra", "Devi", "Ezhil", "Kavin", "Mani", "Ravi", "Selvi"]
_CITIES = ["Chennai", "Madurai", "Salem", "Trichy", "கோவை"]
_CASTES = ["Iyer", "Mudaliar", "Nadar", "Pillai"]


def table[Model: Base](client: CatalystClient, model: type[Model]) -> ZohoTable[Model]:
    return ZohoTable(client, model, UndoLog())


async def save(
    client: CatalystClient,
    model: type[Base],
    records: list[tuple[dict[str, Any], dict[str, str]]],
) -> None:
    """Save many records at once, each given as its fields and copies."""
    target = table(client, model)
    rows = [
        target._stored(target._with_defaults(fields), copies)
        for fields, copies in records
    ]
    for start in range(0, len(rows), _ROWS_IN_ONE_CALL):
        await client.call(
            "POST",
            f"/table/{target.name}/row",
            json=rows[start : start + _ROWS_IN_ONE_CALL],
            repeatable=False,
        )
        print(f"{target.name}: {min(start + _ROWS_IN_ONE_CALL, len(rows))} added")


def invent(number: int, centre: Tenant) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return the account and the profile of a member, the same on every run."""
    chance = random.Random(number)
    account = {
        "id": uuid.uuid5(centre.id, f"account-{number}"),
        "tenant_id": centre.id,
        "email": f"invented-{number}@example.com",
        "hashed_password": "unused",
        "full_name": f"{chance.choice(_NAMES)} {number}",
        "role": UserRole.MEMBER,
        "is_active": True,
    }
    profile = {
        "id": uuid.uuid5(centre.id, f"profile-{number}"),
        "user_id": account["id"],
        "tenant_id": centre.id,
        "gender": Gender.MALE if number % 2 else Gender.FEMALE,
        "status": ProfileStatus.ACTIVE,
        "date_of_birth": date(1990, 1, 1) + timedelta(days=chance.randrange(4000)),
        "city": chance.choice(_CITIES),
        "caste": chance.choice(_CASTES),
        "qualification": "bachelor",
        "profession": "Engineer",
        "siblings_details": "Invented. " * 20,
    }
    return account, profile


async def fill(client: CatalystClient, members: int = MEMBERS) -> None:
    centre = await table(client, Tenant).find(slug=SLUG)
    if centre is None:
        centre = await table(client, Tenant).insert(
            {
                "name": "Invented Centre",
                "slug": SLUG,
                "contact_person": "Invented",
                "contact_email": "office@example.com",
                "contact_number": "+919100000000",
            }
        )
    mine = {"tenant_id": centre.id}
    people = [invent(number, centre) for number in range(members)]

    async def missing(model: type[Base], records: list[dict]) -> list[dict]:
        found = {row["id"] for row in await table(client, model).scan(["id"], mine)}
        return [record for record in records if str(record["id"]) not in found]

    copies = {account["id"]: copies_of(User(**account)) for account, _ in people}
    # Accounts first, or the repair job of a running server might remove profiles.
    accounts = await missing(User, [account for account, _ in people])
    await save(client, User, [(account, {}) for account in accounts])
    profiles = await missing(Profile, [profile for _, profile in people])
    await save(client, Profile, [(p, copies[p["user_id"]]) for p in profiles])

    interests = [
        {
            "id": uuid.uuid5(centre.id, f"interest-{viewer}-{other}"),
            "tenant_id": centre.id,
            "from_profile_id": people[viewer][1]["id"],
            "to_profile_id": people[other][1]["id"],
            "status": ShortlistStatus.ACCEPTED,
        }
        for viewer in range(min(VIEWERS, members))
        # Of the other gender, and among the first that a viewer is shown.
        for other in range(members - 1 - (members + viewer) % 2, VIEWERS, -20)[:5]
    ]
    wanted = await missing(Shortlist, interests)
    await save(client, Shortlist, [(interest, {}) for interest in wanted])


async def remove(client: CatalystClient) -> None:
    centre = await table(client, Tenant).find(slug=SLUG)
    if centre is None:
        return
    # In bulk first, as following every link takes a while for so many members.
    for model in (Shortlist, Profile, User):
        target = table(client, model)
        await target.delete_all(await target.select_all({"tenant_id": centre.id}))
    await delete_with_dependants(client, UndoLog(), [centre])


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--remove", action="store_true", help="remove them again")
    remove_them = parser.parse_args().remove
    prepare()
    client = get_client()
    try:
        await (remove(client) if remove_them else fill(client))
    finally:
        await client.close()
    print("Done.")


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
