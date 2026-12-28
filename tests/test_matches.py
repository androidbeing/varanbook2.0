"""Finding someone: order, filters, and what a member may learn from them."""

from datetime import UTC, date, datetime, timedelta

import pytest

from app.models.partner_preference import PartnerPreference
from app.models.shortlist import ShortlistStatus
from app.routers import matches
from app.services.clock import month_of
from tests.conftest import make_tenant
from tests.helpers import connect, join_plan, make_admin, make_member

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def _photo_links(monkeypatch):
    """No test may need the keys of the file store."""
    monkeypatch.setattr(
        matches._s3, "generate_presigned_get", lambda key: f"https://files/{key}"
    )


SHOWN = {
    "photo_visible": True,
    "birth_visible": True,
    "professional_visible": True,
    "contact_visible": True,
    "horoscope_visible": True,
}


def _born(age: int) -> date:
    return date(date.today().year - age, 1, 1)


async def _person(db, centre, name: str, **fields):
    fields = {"date_of_birth": _born(28), **SHOWN, **fields}
    gender = fields.pop("gender", "female")
    return await make_member(db, centre, gender, {"full_name": name}, **fields)


async def _wish(db, member, **choices) -> None:
    db.add(
        PartnerPreference(
            profile_id=member.profile.id, tenant_id=member.profile.tenant_id, **choices
        )
    )
    await db.flush()


async def _page(client, member, **query) -> dict:
    response = await client.get("/matches", params=query, headers=member.headers)
    assert response.status_code == 200, response.text
    return response.json()


async def _names(client, member, **query) -> list[str]:
    page = await _page(client, member, **query)
    return [m["profile"]["full_name"] for m in page["items"]]


# ── Order ─────────────────────────────────────────────────────────────────────
async def test_the_best_fit_comes_first(client, db):
    centre = await make_tenant(db)
    me = await _person(db, centre, "Me", gender="male")
    long_ago = datetime.now(UTC) - timedelta(days=90)
    await _person(db, centre, "None", date_of_birth=_born(40), city="Salem")
    await _person(
        db, centre, "Both", city="Chennai", created_at=long_ago, qualification="master"
    )
    await _person(
        db,
        centre,
        "Hides work",
        city="West Chennai",
        created_at=long_ago - timedelta(days=1),
        qualification="master",
        professional_visible=False,
    )
    await _wish(
        db,
        me,
        age_min=25,
        age_max=30,
        current_locations=[" chennai"],
        qualifications=["master"],
        castes=[],
    )

    assert await _names(client, me) == ["Both", "Hides work", "None"]
    assert (await _names(client, me, sort="newest"))[0] == "None"
    fits = {
        m["profile"]["full_name"]: {f["choice"]: f["fits"] for f in m["fit"]}
        for m in (await _page(client, me))["items"]
    }
    assert fits == {
        "Both": {"age": True, "lives_in": True, "education": True},
        "Hides work": {"age": True, "lives_in": True, "education": None},
        "None": {"age": False, "lives_in": False, "education": None},
    }


async def test_without_wishes_the_newest_come_first(client, db):
    centre = await make_tenant(db)
    me = await _person(db, centre, "Me", gender="male")
    now = datetime.now(UTC)
    for days, name in ((3, "Old"), (1, "New"), (2, "Middle")):
        await _person(db, centre, name, created_at=now - timedelta(days=days))
    page = await _page(client, me, size=2)
    assert [m["profile"]["full_name"] for m in page["items"]] == ["New", "Middle"]
    assert (page["total"], page["pages"]) == (3, 2)
    assert page["items"][0]["fit"] == []
    assert await _names(client, me, size=2, page=2) == ["Old"]


# ── Filters ───────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "query, fields",
    [
        ({"age_min": 27, "age_max": 28}, {"date_of_birth": _born(35)}),
        ({"height_min": 160}, {"height_cm": 150}),
        ({"marital": ["never_married", "widowed"]}, {"marital_status": "divorced"}),
        ({"education": ["master"]}, {"qualification": "diploma"}),
        ({"lives_in": ["madurai", "salem"]}, {"city": "Erode"}),
        ({"dhosam": ["none"]}, {"dhosam": "chevvai"}),
        ({"same_community": True}, {"caste": "Other"}),
        ({"with_photo": True}, {"photo_keys": []}),
        ({"with_horoscope": True}, {"horoscope_key": None}),
        ({"joined_this_month": True}, {"created_at": "last month"}),
        ({"search": "WANT"}, {"full_name": "Somebody"}),
    ],
)
async def test_each_filter(client, db, query, fields):
    centre = await make_tenant(db)
    me = await _person(db, centre, "Me", gender="male", caste="Mudaliar")
    right = {
        "height_cm": 165,
        "marital_status": "never_married",
        "qualification": "master",
        "city": "Salem",
        "dhosam": "none",
        "caste": "Mudaliar",
        "photo_keys": ["profile_photo/a.jpg"],
        "horoscope_key": "horoscope/a.pdf",
    }
    if "created_at" in fields:
        start, _ = month_of(datetime.now(UTC))
        fields = {"created_at": (start - timedelta(minutes=1)).astimezone(UTC)}
    await _person(db, centre, "Wanted", **right)
    wrong = {**right, **fields}
    await _person(db, centre, wrong.pop("full_name", "Other"), **wrong)

    assert len(await _names(client, me)) == 2
    assert await _names(client, me, **query) == ["Wanted"]


async def test_hidden_details_cannot_be_guessed(client, db):
    centre = await make_tenant(db)
    me = await _person(db, centre, "Me", gender="male")
    hidden = dict.fromkeys([*SHOWN, "personal_visible"], False)
    await _person(
        db,
        centre,
        "Private",
        height_cm=165,
        qualification="master",
        dhosam="none",
        photo_keys=["profile_photo/a.jpg"],
        horoscope_key="horoscope/a.pdf",
        **hidden,
    )
    assert await _names(client, me) == ["Private"]
    for query in (
        {"age_min": 18},
        {"height_min": 60},
        {"education": "master"},
        {"dhosam": "none"},
        {"with_photo": True},
        {"with_horoscope": True},
    ):
        assert await _names(client, me, **query) == [], query


async def test_nobody_within_the_ages_suggests_a_wider_range(client, db):
    centre = await make_tenant(db)
    me = await _person(db, centre, "Me", gender="male")
    await _person(db, centre, "Anu", date_of_birth=_born(26), city="Salem")
    await _person(db, centre, "Banu", date_of_birth=_born(26), city="Erode")

    page = await _page(client, me, age_min=28, age_max=30, lives_in="salem")
    assert page["wider_ages"] == {"age_min": 26, "age_max": 32, "more": 1}
    assert (await _page(client, me, age_min=40))["wider_ages"] is None
    assert (await _page(client, me, lives_in="Theni"))["wider_ages"] is None
    assert (await _page(client, me))["wider_ages"] is None


async def test_wrong_filters_are_refused(client, db):
    me = await _person(db, await make_tenant(db), "Me")
    for query in ({"age_min": 3}, {"dhosam": "x"}, {"sort": "x"}, {"size": 1000}):
        response = await client.get("/matches", params=query, headers=me.headers)
        assert response.status_code == 422, query


# ── Who may look ──────────────────────────────────────────────────────────────
async def test_only_approved_members_look(client, db):
    centre = await make_tenant(db)
    waiting = await _person(db, centre, "Waiting", status="pending")
    staff = await make_admin(db, centre)
    for path in ("/matches", "/saved"):
        refused = await client.get(path, headers=waiting.headers)
        assert (refused.status_code, refused.json()["code"]) == (403, "not_approved")
        assert (await client.get(path, headers=staff)).status_code == 403


async def test_a_centre_may_keep_communities_apart(client, db):
    centre = await make_tenant(db, caste_locked=True)
    me = await _person(db, centre, "Me", gender="male")
    await _person(db, centre, "Same", caste="Mudaliar")
    await _person(db, centre, "Other", caste="Nadar")
    page = await _page(client, me)
    assert (page["items"], page["caste_missing"]) == ([], True)
    me.profile.caste = "Mudaliar"
    await db.flush()
    assert await _names(client, me) == ["Same"]


# ── One profile ───────────────────────────────────────────────────────────────
async def test_the_interest_between_two(client, db):
    centre = await make_tenant(db)
    me = await _person(db, centre, "Me", gender="male")
    anu = await _person(db, centre, "Anu", mobile="+919876543210")

    async def interest() -> tuple | None:
        path = f"/matches/{anu.profile.id}"
        one = (await client.get(path, headers=me.headers)).json()
        [listed] = (await _page(client, me))["items"]
        assert one == {**listed, "profile": one["profile"]}
        seen = one["interest"]
        return seen and (seen["sent"], seen["status"], one["profile"]["mobile"])

    assert await interest() is None
    mine = await connect(db, me, anu, ShortlistStatus.SHORTLISTED)
    assert await interest() == (True, "shortlisted", None)
    # Both wrote before they saw the other's. This one can be answered.
    await connect(db, anu, me, ShortlistStatus.SHORTLISTED)
    assert await interest() == (False, "shortlisted", None)
    mine.status = ShortlistStatus.ACCEPTED
    await db.flush()
    assert await interest() == (True, "accepted", "+919876543210")


async def test_how_many_interests_are_left(client, db):
    centre = await make_tenant(db)
    me = await _person(db, centre, "Me", gender="male")

    async def allowance() -> dict:
        path = "/matches/allowance"
        return (await client.get(path, headers=me.headers)).json()

    assert await allowance() == {"has_plan": False, "left": None}
    await join_plan(db, me.user, most=3)
    await connect(db, me, await _person(db, centre, "Anu"))
    assert await allowance() == {"has_plan": True, "left": 2}


async def test_a_plan_without_a_limit(client, db):
    me = await _person(db, await make_tenant(db), "Me")
    await join_plan(db, me.user)
    left = await client.get("/matches/allowance", headers=me.headers)
    assert left.json() == {"has_plan": True, "left": None}


# ── Saving ────────────────────────────────────────────────────────────────────
async def test_saving_is_private(client, db):
    centre = await make_tenant(db)
    me = await _person(db, centre, "Me", gender="male")
    anu, banu = await _person(db, centre, "Anu"), await _person(db, centre, "Banu")

    async def saved(member) -> list[str]:
        answer = await client.get("/saved", headers=member.headers)
        return sorted(m["profile"]["full_name"] for m in answer.json())

    for other in (anu, anu, banu):
        path = f"/saved/{other.profile.id}"
        assert (await client.put(path, headers=me.headers)).status_code == 204
    assert await saved(me) == ["Anu", "Banu"]
    assert await saved(anu) == []
    received = await client.get("/shortlists/received-interests", headers=anu.headers)
    assert received.json()["total"] == 0
    listed = (await _page(client, me))["items"]
    assert all(m["saved"] for m in listed)

    # Someone who hides their profile leaves the list, and returns to it.
    banu.profile.status = "suspended"
    await db.flush()
    assert await saved(me) == ["Anu"]
    path = f"/saved/{anu.profile.id}"
    assert (await client.delete(path, headers=me.headers)).status_code == 204
    assert await saved(me) == []


async def test_what_cannot_be_saved(client, db):
    centre = await make_tenant(db)
    me = await _person(db, centre, "Me", gender="male")
    waiting = await _person(db, centre, "Waiting", status="pending")
    for other in (me, waiting):
        path = f"/saved/{other.profile.id}"
        assert (await client.put(path, headers=me.headers)).status_code == 404
