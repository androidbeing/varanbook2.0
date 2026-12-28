"""
Use the whole app on Data Store, as members and staff do, and time it.

It starts the real server code without a web address, so nothing is published. It
adds invented people at @example.com, sends no email, and removes its own records
at the end. It refuses to run outside the Development environment:

    DATA_BACKEND=zoho python -m scripts.catalyst.check_app
"""

import asyncio
import statistics
import sys
import time
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from fastapi import FastAPI

from app.auth.jwt import create_access_token
from app.config import get_settings
from app.database import Base
from app.models.audit_log import AuditLog
from app.models.membership_plan import MembershipPlanTemplate
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.services.account_deletion import ERASE_AFTER, erase_due_accounts
from app.stores import Scope, get_client, open_uow
from app.stores.zoho.client import CatalystClient
from app.stores.zoho.dependants import delete_with_dependants
from app.stores.zoho.table import UndoLog, ZohoTable
from scripts.catalyst.common import prepare

EVERYONE = Scope.all_centres()
PASSWORD = "Invented@123"
BROWSING_TRIES = 10


class NoFiles:
    """The invented members have no files, so none may be deleted."""

    def delete_object(self, object_key: str) -> None:
        raise RuntimeError("An invented member should have no files.")


class CheckRun:
    def __init__(self, app: FastAPI, client: CatalystClient) -> None:
        self.app = app
        self.client = client
        self.name = f"check-{uuid.uuid4().hex[:8]}"
        self.results: list[bool] = []
        self.times: list[tuple[float, int, str]] = []  # seconds, questions to Zoho
        self.calls = 0
        send = client.call

        async def counted(*args: Any, **options: Any) -> Any:
            self.calls += 1
            return await send(*args, **options)

        client.call = counted

    def report(self, what: str, passed: bool, seen: object = "") -> None:
        self.results.append(passed)
        print(f"{'pass' if passed else 'FAIL'}  {what}  {seen}")

    def email(self, who: str) -> str:
        return f"{self.name}-{who}@example.com"

    async def ask(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        expect: int = 200,
        **options: Any,
    ) -> Any:
        """Send one request and return its answer. A wrong status ends the run."""
        start, calls = time.perf_counter(), self.calls
        answer = await self.web.request(method, path, headers=headers, **options)
        seconds = time.perf_counter() - start
        self.times.append((seconds, self.calls - calls, f"{method} {path}"))
        if answer.status_code != expect:
            raise RuntimeError(
                f"{method} {path}: {answer.status_code}, not {expect}: {answer.text}"
            )
        return answer.json() if answer.content else None

    async def sign_in(self, who: str, password: str = PASSWORD) -> dict[str, str]:
        body = {"email": self.email(who), "password": password}
        tokens = await self.ask("POST", "/auth/login", json=body)
        return {"Authorization": f"Bearer {tokens['access_token']}"}

    async def add_centre(
        self, admin: dict[str, str], number: int
    ) -> tuple[dict[str, Any], dict[str, str]]:
        """Return a new centre and the sign-in of its staff member."""
        centre = await self.ask(
            "POST",
            "/admin/tenants/",
            admin,
            201,
            json={
                "name": f"Check Centre {number}",
                "slug": f"{self.name}-{number}",
                "contact_email": self.email("office"),
                "contact_person": "Invented",
                "contact_number": "+919100000000",
                "pin": "600001",
                "castes": ["ஐயர்", "Iyer"],
                "can_override_plan_prices": True,
            },
        )
        staff = await self.ask(
            "POST",
            "/users/admin",
            admin,
            201,
            json={
                "tenant_id": centre["id"],
                "email": self.email(f"staff-{number}"),
                "full_name": "Invented Staff",
            },
        )
        return centre, await self.sign_in(f"staff-{number}", staff["temp_password"])

    async def run(self) -> bool:
        try:
            async with (
                self.app.router.lifespan_context(self.app),
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=self.app),
                    base_url="http://check",
                    # The activity log keeps it, which is how `clean_up` finds rows.
                    headers={"User-Agent": self.name},
                ) as self.web,
            ):
                self.report("The server starts", True)
                try:
                    await self.use_the_app()
                except Exception as exc:
                    self.report("The run reaches its end", False, repr(exc))
                await self.clean_up()
        except Exception as exc:
            self.report("The server starts and the records are removed", False, exc)
        self.show_times()
        return all(self.results)

    async def use_the_app(self) -> None:
        async with open_uow() as uow:
            account = await uow.accounts(EVERYONE).create(
                email=self.email("admin"),
                hashed_password="unused",
                full_name="Invented Admin",
                role=UserRole.SUPER_ADMIN,
            )
        token = create_access_token(account.id, None, account.role.value)
        admin = {"Authorization": f"Bearer {token}"}

        centre, staff = await self.add_centre(admin, 1)
        _, other_staff = await self.add_centre(admin, 2)
        self.report("Centres and staff are added", True)

        people = await self.join(centre["slug"], staff)
        await self.check_browsing(people, staff, other_staff)
        await self.check_memberships(people, admin, staff)
        await self.check_interests(people)
        await self.check_safety(people, staff)
        await self.check_sessions()
        await self.check_deletion(people)
        logged = await self.table(AuditLog).count({"user_agent": self.name})
        self.report("Changes are in the activity log", logged > 10, logged)

    async def join(
        self, slug: str, staff: dict[str, str]
    ) -> dict[str, tuple[dict[str, str], dict[str, Any]]]:
        """Return each member's sign-in and profile."""
        await self.ask(
            "PUT", "/self-registration/status", staff, json={"enabled": True}
        )
        people = {}
        for who, gender in (("ravi", "male"), ("anu", "female"), ("banu", "female")):
            body = {
                "full_name": who.title(),
                "email": self.email(who),
                "gender": gender,
                "password": PASSWORD,
            }
            await self.ask("POST", f"/public/register/{slug}", None, 201, json=body)
            headers = await self.sign_in(who)
            profile = await self.ask(
                "PATCH",
                "/profiles/me",
                headers,
                json={
                    "city": "சென்னை",
                    "date_of_birth": "1998-05-17",
                    "caste": "Iyer",
                    "mobile": "9100000001",
                },
            )
            people[who] = (headers, profile)
        self.report("Members without a phone number can join", True)
        waiting = await self.ask("GET", "/profiles/waiting", staff)
        names = [person["full_name"] for person in waiting["items"]]
        unseen = await self.web.get("/profiles/", headers=people["ravi"][0])
        self.report(
            "New members wait for approval, the oldest first",
            names == ["Ravi", "Anu", "Banu"] and unseen.status_code == 403,
            names,
        )
        for _, profile in people.values():
            await self.ask("POST", f"/profiles/{profile['id']}/approve", staff)
        self.report("Tamil is kept", people["anu"][1]["city"] == "சென்னை")
        await self.ask("POST", f"/public/register/{slug}", None, 409, json=body)
        self.report("An email address can join only once", True)
        await self.ask(
            "PATCH", "/profiles/me", people["ravi"][0], 422, json={"city": "Chennai 😀"}
        )
        self.report("An emoji is refused with an explanation", True)
        return people

    async def check_browsing(self, people, staff, other_staff) -> None:
        ravi, _ = people["ravi"]
        anu_id = people["anu"][1]["id"]

        async def names(headers, **filters) -> list[str]:
            page = await self.ask("GET", "/profiles/", headers, params=filters)
            return sorted(p["full_name"] for p in page["items"])

        seen = await names(ravi)
        self.report("A member sees the other side", seen == ["Anu", "Banu"], seen)
        seen = await names(staff, gender="male", city="சென்")
        self.report("Filters work", seen == ["Ravi"], seen)
        seen = await names(other_staff)
        self.report("Another centre sees nobody", seen == [], seen)
        answer = await self.web.get(f"/profiles/{anu_id}", headers=other_staff)
        self.report(
            "Another centre cannot open a profile",
            answer.status_code in (403, 404),
            answer.status_code,
        )
        wanted = {"age_min": 25, "castes": ["ஐயர்"]}
        url = f"/profiles/{people['ravi'][1]['id']}/preferences"
        await self.ask("PUT", url, ravi, json=wanted)
        kept = await self.ask("GET", url, ravi)
        self.report("Partner preferences are kept", kept["castes"] == ["ஐயர்"])

        durations = []
        for _ in range(BROWSING_TRIES):
            await names(ravi)
            durations.append(self.times[-1][0])
        start = time.perf_counter()
        await self.client.query("SELECT ROWID FROM tenants LIMIT 0, 1")
        one = time.perf_counter() - start
        # Not a pass or a failure, as it depends on where this runs. The proof
        # with 5,000 members (003 T008) must run near Zoho's data centre in India.
        print(
            f"note  Browsing takes {statistics.median(durations):.2f} s, at most"
            f" {max(durations):.2f} s, with {self.times[-1][1]} questions to Zoho."
            f" One simple question takes {one:.2f} s from here."
        )

    async def check_interests(self, people) -> None:
        ravi, _ = people["ravi"]
        anu, profile = people["anu"]
        body = {"to_profile_id": profile["id"]}
        both = await asyncio.gather(
            *(self.web.post("/shortlists/", json=body, headers=ravi) for _ in range(2))
        )
        codes = sorted(answer.status_code for answer in both)
        received = await self.ask("GET", "/shortlists/received-interests", anu)
        self.report(
            "Of two identical interests at once, one is kept",
            codes == [201, 409] and len(received["items"]) == 1,
            codes,
        )

        async def number() -> str | None:
            page = await self.ask("GET", "/profiles/", ravi)
            return next(p["mobile"] for p in page["items"] if p["id"] == profile["id"])

        before = await number()
        url = f"/shortlists/{received['items'][0]['shortlist_id']}"
        await self.ask("PATCH", url, anu, json={"status": "accepted"})
        self.report(
            "A phone number shows only after acceptance",
            before is None and await number() == "+919100000001",
        )

    async def check_memberships(self, people, admin, staff) -> None:
        plans = await self.ask("GET", "/admin/plan-templates/", admin)
        # Plans must differ in length, and only three lengths are allowed.
        free = {3, 6, 12} - {plan["duration_months"] for plan in plans}
        if free:
            body = {
                "name": self.name,
                "duration_months": min(free),
                "base_price_inr": "1799.50",
            }
            plan = await self.ask(
                "POST", "/admin/plan-templates/", admin, 201, json=body
            )
        else:
            plan = plans[0]
        await self.ask(
            "PUT",
            f"/plans/{plan['id']}/price",
            staff,
            json={"custom_price_inr": "1499.25"},
        )
        ravi, _ = people["ravi"]
        interest = {"to_profile_id": people["anu"][1]["id"]}
        refused = await self.ask("POST", "/shortlists/", ravi, 403, json=interest)
        self.report(
            "Sending an interest needs a plan", refused["code"] == "plan_required"
        )
        # Anu's stays as a payment record when she leaves.
        for who in ("anu", "ravi"):
            body = {
                "user_id": people[who][1]["user_id"],
                "plan_template_id": plan["id"],
            }
            joined = await self.ask("POST", "/subscriptions", staff, 201, json=body)
        self.report(
            "The centre's own price is exact",
            joined["price_paid_inr"] == "1499.25",
            joined["price_paid_inr"],
        )
        await self.ask("POST", "/subscriptions", staff, 409, json=body)
        mine = await self.ask("GET", "/subscriptions/me", ravi)
        self.report(
            "A member has one membership at a time", mine["plan_name"] == plan["name"]
        )

    async def check_safety(self, people, staff) -> None:
        ravi, _ = people["ravi"]
        banu, profile = people["banu"]
        body = {"profile_id": profile["id"]}
        await self.ask("POST", "/safety/blocks", ravi, 201, json=body)
        hidden = await self.ask("GET", "/profiles/", banu)
        await self.ask("DELETE", f"/safety/blocks/{profile['id']}", ravi, 204)
        shown = await self.ask("GET", "/profiles/", banu)
        self.report(
            "Blocking hides both members until it is undone",
            (hidden["total"], shown["total"]) == (0, 1),
        )
        body["reason"] = "other"
        await self.ask("POST", "/safety/reports", ravi, 201, json=body)
        reports = await self.ask("GET", "/safety/reports", staff)
        [item] = reports["items"]
        done = await self.ask(
            "PATCH",
            f"/safety/reports/{item['id']}",
            staff,
            json={"status": "resolved"},
        )
        self.report("Staff can resolve a report", done["status"] == "resolved")

    async def check_sessions(self) -> None:
        body = {"email": self.email("banu"), "password": PASSWORD}
        first = await self.ask("POST", "/auth/login", json=body)
        old = {"refresh_token": first["refresh_token"]}
        await self.ask("POST", "/auth/refresh", json=old)
        await self.ask("POST", "/auth/refresh", None, 401, json=old)
        self.report("A sign-in can be renewed once", True)

    async def check_deletion(self, people) -> None:
        anu, profile = people["anu"]
        device = {"token": self.name, "platform": "android"}
        await self.ask("POST", "/users/me/devices", anu, json=device)
        await self.ask("POST", "/users/me/deletion", anu, json={"password": PASSWORD})
        await self.ask("GET", "/users/me", anu, 401)
        page = await self.ask("GET", "/profiles/", people["ravi"][0])
        self.report("A member who leaves is hidden at once", page["total"] == 1)

        long_ago = datetime.now(UTC) - ERASE_AFTER - timedelta(days=1)
        async with open_uow() as uow:
            accounts = uow.accounts(EVERYONE)
            account = await accounts.get(uuid.UUID(profile["user_id"]))
            await accounts.update(account, deletion_requested_at=long_ago)
            due = await accounts.list_awaiting_erasure(datetime.now(UTC) - ERASE_AFTER)
            if [person.id for person in due] != [account.id]:
                self.report("Only the invented member is due for erasure", False)
                return
            await erase_due_accounts(uow, NoFiles())
            left = await accounts.get(account.id)
            gone = await uow.profiles(EVERYONE).find_by_account(account.id)
        self.report(
            "Personal details are erased and the payment record stays",
            (left.full_name, left.email, gone) == ("Deleted member", None, None),
        )

    # ── Afterwards ────────────────────────────────────────────────────────────
    def table[Model: Base](self, model: type[Model]) -> ZohoTable[Model]:
        return ZohoTable(self.client, model, UndoLog())

    async def clean_up(self) -> None:
        """Remove what this run added, found by the name that only it has."""

        async def own(model: type[Base], **equals: Any) -> Sequence[Base]:
            return await self.table(model).select_all(equals)

        slugs = [f"{self.name}-1", f"{self.name}-2"]
        # Important actions are logged by who did them.
        doers = [self.email(who) for who in ("admin", "staff-1", "staff-2")]
        doer_ids = [account.id for account in await own(User, email=doers)]

        async def left() -> list[Sequence[Base]]:
            return [
                await own(AuditLog, user_agent=self.name),
                await own(AuditLog, user_id=doer_ids) if doer_ids else [],
                await own(Tenant, slug=slugs),
                await own(MembershipPlanTemplate, name=self.name),
                await own(User, email=self.email("admin")),
            ]

        # In this order, as a plan cannot go while a membership needs it.
        for records in await left():
            await delete_with_dependants(self.client, UndoLog(), records)
        self.report("The invented records are removed", not any(await left()))

    def show_times(self) -> None:
        if not self.times:
            return
        middle = statistics.median(seconds for seconds, _, _ in self.times)
        print(f"\n{len(self.times)} requests, middle {middle:.2f} s. The slowest:")
        for seconds, calls, request in sorted(self.times, reverse=True)[:12]:
            print(f"{seconds:6.2f} s  {calls:2} questions to Zoho  {request}")


async def main() -> int:
    prepare()
    address = get_settings().DATABASE_URL
    print(f"DATABASE_URL is {'set' if address else 'not set'}.")

    from app.main import create_app

    passed = await CheckRun(create_app(), get_client()).run()
    print("\nEverything passed." if passed else "\nSomething failed.")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
