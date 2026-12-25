"""
Measure 20 members browsing at the same time, among the invented members.

Run `scripts.catalyst.seed_invented` first. The goal is 95 of 100 requests within
one second. It only counts near Zoho's data centre in India, as elsewhere most of
the time is distance:

    DATA_BACKEND=zoho python -m scripts.catalyst.load_test
"""

import asyncio
import random
import statistics
import sys
import time
from collections import defaultdict

import httpx
from fastapi import FastAPI

from app.auth.jwt import create_access_token
from app.middleware.rate_limit import limiter
from app.models.profile import Profile
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.stores import get_client
from app.stores.zoho.client import CatalystClient
from scripts.catalyst.common import prepare
from scripts.catalyst.seed_invented import SLUG, VIEWERS, invent, table

GOAL = 1.0  # second
ROUNDS = 10

# What members do, and how often in ten requests.
ACTIONS = {
    "first page": (5, {}),
    "a later page": (3, {"page": 7}),
    "search by city": (2, {"city": "madurai"}),
}


def slowest_of_95(times: list[float]) -> float:
    """Return the time within which 95 of 100 finished."""
    return sorted(times)[max(0, -(-len(times) * 95 // 100) - 1)]


async def measure(app: FastAPI, client: CatalystClient, rounds: int = ROUNDS) -> bool:
    centre = await table(client, Tenant).find(slug=SLUG)
    if centre is None:
        print("Run scripts.catalyst.seed_invented first.")
        return False
    total = await table(client, Profile).count({"tenant_id": centre.id})
    await table(client, User).count({"tenant_id": centre.id})  # opens a connection
    start = time.perf_counter()
    await client.query("SELECT ROWID FROM tenants LIMIT 0, 1")
    one = time.perf_counter() - start
    print(f"{total} members. One simple question to Zoho takes {one:.3f} s from here.")

    times: dict[str, list[float]] = defaultdict(list)
    wrong: list[str] = []

    async def browse(web: httpx.AsyncClient, number: int) -> None:
        account, _ = invent(number, centre)
        token = create_access_token(account["id"], centre.id, UserRole.MEMBER.value)
        headers = {"Authorization": f"Bearer {token}"}
        actions = [name for name, (often, _) in ACTIONS.items() for _ in range(often)]
        chance = random.Random(number)
        for _ in range(rounds):
            action = chance.choice(actions)
            began = time.perf_counter()
            answer = await web.get(
                "/profiles/", params=ACTIONS[action][1], headers=headers
            )
            times[action].append(time.perf_counter() - began)
            expected = "male" if number % 2 == 0 else "female"
            body = answer.json()
            if answer.status_code != 200:
                wrong.append(f"{action}: {answer.status_code}")
            elif action != "search by city" and body["total"] != total // 2:
                wrong.append(f"{action}: {body['total']} found")
            elif any(item["gender"] != expected for item in body["items"]):
                wrong.append(f"{action}: wrong members")

    limiter.enabled = False  # all requests come from one address here
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://check"
        ) as web:
            # The first call of each connection is slower, as on a new server.
            await asyncio.gather(*(browse(web, number) for number in range(VIEWERS)))
    finally:
        limiter.enabled = True

    everything = [t for some in times.values() for t in some]
    for action, some in [*times.items(), ("all", everything)]:
        print(
            f"{action:15} {len(some):4} requests"
            f"  middle {statistics.median(some):5.2f} s"
            f"  95 of 100 within {slowest_of_95(some):5.2f} s"
            f"  longest {max(some):5.2f} s"
        )
    print(f"Wrong answers: {len(wrong)} {sorted(set(wrong))[:5]}")
    fast = slowest_of_95(everything) <= GOAL
    print("The goal is met." if fast else "The goal is not met.")
    return fast and not wrong


async def main() -> int:
    prepare()
    from app.main import create_app

    client = get_client()
    try:
        return 0 if await measure(create_app(), client) else 1
    finally:
        await client.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
