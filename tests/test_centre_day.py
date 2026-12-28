"""What a centre's staff see on the Today page, and about their members."""

from datetime import UTC, date, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.models.profile import ProfileStatus
from app.models.safety import MemberReport
from app.models.shortlist import ShortlistStatus
from app.models.user import UserRole
from app.services.clock import INDIA
from tests.conftest import make_tenant, make_user
from tests.helpers import (
    connect,
    headers_for,
    join_plan,
    make_admin,
    make_member,
    report_payment,
)

pytestmark = pytest.mark.asyncio

NOW = datetime.now(UTC)


async def _get(client: AsyncClient, url: str, headers: dict, **params) -> dict:
    response = await client.get(url, headers=headers, params=params)
    assert response.status_code == 200, response.text
    return response.json()


async def _waiting(db, centre, name: str, days: int):
    return await make_member(
        db,
        centre,
        "female",
        {"full_name": name},
        status=ProfileStatus.PENDING,
        created_at=NOW - timedelta(days=days),
    )


# ── Today ─────────────────────────────────────────────────────────────────────
async def test_the_longest_waiting_come_first(client, db):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    new, old = [
        await _waiting(db, centre, n, d) for n, d in (("Meena", 1), ("Kavitha", 9))
    ]
    manoj = await make_member(db, centre, "male", {"full_name": "Manoj"})
    for days, status in ((3, "open"), (20, "resolved")):
        db.add(
            MemberReport(
                tenant_id=centre.id,
                reporter_user_id=new.user.id,
                reported_user_id=manoj.user.id,
                reason="already_married",
                status=status,
                created_at=NOW - timedelta(days=days),
            )
        )
    arun = await make_member(db, centre, "male", {"full_name": "Arun"})
    await report_payment(db, arun.user, created_at=NOW - timedelta(days=5))
    await db.flush()

    today = await _get(client, "/centre/today", staff)
    assert [(w["kind"], w["count"]) for w in today["waiting"]] == [
        ("approval", 2),
        ("payment", 1),
        ("report", 1),
    ]
    assert [(i["kind"], i["name"]) for i in today["longest"]] == [
        ("approval", "Kavitha"),
        ("payment", "Arun"),
        ("report", "Manoj"),
        ("approval", "Meena"),
    ]
    assert today["longest"][0]["id"] == str(old.profile.id)
    assert today["waiting"][0]["oldest_at"] == today["longest"][0]["since"]


async def test_a_quiet_day_and_a_new_centre(client, db):
    staff = await make_admin(db, await make_tenant(db))
    today = await _get(client, "/centre/today", staff)
    assert [(w["count"], w["oldest_at"]) for w in today["waiting"]] == [(0, None)] * 3
    assert (today["longest"], today["plans_ending"]) == ([], 0)
    assert today["members"] == {
        "visible": 0,
        "hidden": 0,
        "married": 0,
        "new_this_month": 0,
    }
    # Prices are done, as this centre may not change them.
    assert today["setup"] == {
        "logo": False,
        "payment": False,
        "communities": False,
        "prices": True,
        "joining": False,
    }


async def test_counts_of_members_and_setup(client, db):
    centre = await make_tenant(
        db,
        logo_key="tenant_logo/x/1.png",
        upi_id="centre@upi",
        castes=["Nadar"],
        can_override_plan_prices=True,
        self_registration_enabled=True,
    )
    staff = await make_admin(db, centre)
    long_ago = NOW - timedelta(days=70)
    for status, joined in (
        (ProfileStatus.ACTIVE, NOW),
        (ProfileStatus.ACTIVE, long_ago),
        (ProfileStatus.SUSPENDED, long_ago),
        (ProfileStatus.DRAFT, long_ago),
        (ProfileStatus.MATCHED, long_ago),
        (ProfileStatus.DECLINED, long_ago),
    ):
        await make_member(db, centre, "male", status=status, created_at=joined)
    today = await _get(client, "/centre/today", staff)
    assert today["members"] == {
        "visible": 2,
        "hidden": 2,
        "married": 1,
        "new_this_month": 1,
    }
    done = ("logo", "payment", "communities", "joining")
    assert today["setup"] == {**dict.fromkeys(done, True), "prices": False}


async def test_only_plans_that_end_this_month_are_counted(client, db):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    next_month = (NOW.astimezone(INDIA).replace(day=1) + timedelta(days=32)).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    for ends, status in (
        (next_month - timedelta(seconds=1), "active"),
        (next_month, "active"),
        (NOW - timedelta(days=1), "expired"),
    ):
        member = await make_member(db, centre, "male")
        await join_plan(db, member.user, status=status, expires_at=ends)
    today = await _get(client, "/centre/today", staff)
    assert today["plans_ending"] == 1


async def test_only_for_the_staff_of_a_centre(client, db):
    centre = await make_tenant(db)
    member = await make_member(db, centre, "male")
    platform = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    for headers in (member.headers, platform):
        for path in ("today", "members", f"members/{member.profile.id}"):
            response = await client.get(f"/centre/{path}", headers=headers)
            assert response.status_code == 403


# ── The list of members ───────────────────────────────────────────────────────
async def test_find_members(client, db):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    anu = await make_member(
        db, centre, "female", {"full_name": "Anu"}, mobile="+919876543210"
    )
    await join_plan(db, anu.user, status="expired", expires_at=NOW - timedelta(days=9))
    await join_plan(db, anu.user)
    bala = await make_member(db, centre, "male", {"full_name": "Bala"}, city="Salem")
    await join_plan(db, bala.user, status="cancelled")
    await _waiting(db, centre, "Chitra", 1)

    async def names(**params) -> list[str]:
        page = await _get(client, "/centre/members", staff, **params)
        assert page["total"] == len(page["items"])
        return sorted(row["name"] for row in page["items"])

    assert await names() == ["Anu", "Bala", "Chitra"]
    assert await names(status="pending") == ["Chitra"]
    assert await names(plan="none") == ["Bala", "Chitra"]
    assert await names(plan="none", status="active") == ["Bala"]
    assert await names(search="an") == ["Anu"]
    for phone in ("98765 43210", "+91 98765", "09876543210"):
        assert await names(search=phone) == ["Anu"]
    assert await names(search="123") == []

    rows = (await _get(client, "/centre/members", staff))["items"]
    plans = {row["name"]: row["plan"] and row["plan"]["status"] for row in rows}
    assert plans == {"Anu": "active", "Bala": "cancelled", "Chitra": None}


async def test_members_cannot_search_by_phone(client, db):
    centre = await make_tenant(db)
    ravi = await make_member(db, centre, "male")
    await make_member(db, centre, "female", mobile="+919876543210")
    page = await _get(client, "/profiles/", ravi.headers, search="9876543210")
    assert page["total"] == 0


# ── One member ────────────────────────────────────────────────────────────────
async def test_overview(client, db):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    karthik = await make_member(db, centre, "male", {"phone_verified_at": NOW})
    priya = await make_member(db, centre, "female", {"full_name": "Priya"})
    anu = await make_member(db, centre, "female", {"full_name": "Anu"})
    await join_plan(db, karthik.user, most=20)
    await connect(db, karthik, priya, ShortlistStatus.SHORTLISTED)
    await connect(db, anu, karthik)

    seen = await _get(client, f"/centre/members/{karthik.profile.id}", staff)
    assert seen["phone_checked"] is True
    assert (seen["interests_used"], seen["interests_allowed"]) == (1, 20)
    assert [p["status"] for p in seen["plans"]] == ["active"]
    assert {(i["name"], i["sent"], i["status"]) for i in seen["interests"]} == {
        ("Priya", True, "shortlisted"),
        ("Anu", False, "accepted"),
    }
    assert (seen["notes"], seen["duplicates"]) == ([], [])

    without = await _get(client, f"/centre/members/{priya.profile.id}", staff)
    assert (without["interests_used"], without["interests_allowed"]) == (None, None)


async def test_likely_duplicates(client, db):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    born = date(2000, 8, 9)

    async def person(name: str, gender="female", in_centre=centre, **fields):
        return await make_member(
            db,
            in_centre,
            gender,
            {"full_name": name},
            **{"date_of_birth": born, **fields},
        )

    new = await person("Kavitha R")
    old = await person("KAVITHA Ramesh", created_at=NOW - timedelta(days=700))
    await person("Kavitha S", date_of_birth=date(2000, 8, 8))
    await person("Kavya R")
    await person("Kavitha R", in_centre=await make_tenant(db))
    seen = await _get(client, f"/centre/members/{new.profile.id}", staff)
    assert [d["profile_id"] for d in seen["duplicates"]] == [str(old.profile.id)]


async def test_staff_notes_stay_with_the_staff(client, db):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    member = await make_member(db, centre, "male")
    url = f"/centre/members/{member.profile.id}"

    assert (
        await client.post(f"{url}/notes", json={"body": "  "}, headers=staff)
    ).status_code == 422
    note = {"body": " Father prefers calls after 6 PM. "}
    assert (
        await client.post(f"{url}/notes", json=note, headers=member.headers)
    ).status_code == 403
    added = await client.post(f"{url}/notes", json=note, headers=staff)
    assert added.status_code == 201, added.text
    [seen] = (await _get(client, url, staff))["notes"]
    assert seen["body"] == "Father prefers calls after 6 PM."
    own = await client.get("/profiles/me", headers=member.headers)
    assert "6 PM" not in own.text

    remove = f"/centre/notes/{seen['id']}"
    assert (await client.delete(remove, headers=staff)).status_code == 204
    assert (await client.delete(remove, headers=staff)).status_code == 404
    assert (await _get(client, url, staff))["notes"] == []


async def test_deleting_a_member_deletes_the_notes(client, db):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    member = await make_member(db, centre, "male")
    url = f"/centre/members/{member.profile.id}"
    await client.post(f"{url}/notes", json={"body": "Call later"}, headers=staff)
    gone = await client.delete(f"/profiles/{member.profile.id}", headers=staff)
    assert gone.status_code == 204, gone.text


# ── Deciding ──────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("final", [False, True])
async def test_asking_for_changes_or_declining_for_good(client, db, final):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    person = await _waiting(db, centre, "Kavitha", 1)
    declined = await client.post(
        f"/profiles/{person.profile.id}/decline",
        json={"reason": "Not from here", "final": final},
        headers=staff,
    )
    assert declined.json()["decline_final"] is final, declined.text
    again = await client.post("/profiles/me/request-approval", headers=person.headers)
    if final:
        assert (again.status_code, again.json()["code"]) == (409, "decline_final")
    else:
        assert (again.status_code, again.json()["status"]) == (200, "pending")


async def test_a_report_leads_to_the_profile(client, db):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    one, two = [await make_member(db, centre, g) for g in ("male", "female")]
    body = {"profile_id": str(one.profile.id), "reason": "already_married"}
    sent = await client.post("/safety/reports", json=body, headers=two.headers)
    assert sent.status_code == 201, sent.text
    [report] = (await _get(client, "/safety/reports", staff))["items"]
    assert report["reported_profile_id"] == str(one.profile.id)


# ── Pairs of families ─────────────────────────────────────────────────────────
async def test_staff_follow_two_families(client, db):
    centre = await make_tenant(db)
    staff = await make_admin(db, centre)
    priya = await make_member(db, centre, "female", {"full_name": "Priya"})
    arun = await make_member(db, centre, "male", {"full_name": "Arun"})
    ravi = await make_member(db, centre, "male", {"full_name": "Ravi"})
    waiting = await connect(db, arun, priya, ShortlistStatus.SHORTLISTED)
    pair = await connect(db, ravi, priya)

    async def at(place: str) -> list:
        page = await _get(client, "/centre/interests", staff, place=place)
        assert page["total"] == len(page["items"])
        return [(p["sender"]["name"], p["note"]) for p in page["items"]]

    async def move(interest, headers=staff, **body) -> int:
        url = f"/centre/interests/{interest.id}/place"
        return (await client.put(url, json=body, headers=headers)).status_code

    assert await at("waiting") == [("Arun", None)]
    assert await at("accepted") == [("Ravi", None)]
    assert await move(waiting, place="meeting") == 409
    assert await move(pair, place="waiting") == 422
    assert await move(pair, headers_for(priya.user), place="fixed") == 403
    assert await move(pair, place="meeting", note=" Visit on 27 Dec ") == 204
    assert await at("accepted") == []
    assert await at("meeting") == [("Ravi", "Visit on 27 Dec")]
    assert await move(pair, place="fixed") == 204
    assert await at("fixed") == [("Ravi", None)]

    # The families do not learn what the staff write.
    seen = await _get(client, "/shortlists/received-interests", headers_for(priya.user))
    assert "stage" not in str(seen)

    ended = await client.post(
        f"/shortlists/connections/{ravi.profile.id}/end",
        headers=headers_for(priya.user),
    )
    assert ended.status_code == 204
    assert await at("fixed") == []
