"""Private alerts reach each signed-in device, unless the person switched them off."""

from datetime import UTC, datetime

import pytest
import pytest_asyncio
from firebase_admin import messaging

from app.config import get_settings
from app.models.profile import ProfileStatus
from app.models.shortlist import ShortlistStatus
from app.models.tenant import Tenant
from app.models.user import UserRole
from app.routers import notifications
from app.services import notification
from app.stores import Scope
from app.stores.postgres.unit_of_work import PostgresUnitOfWork
from tests.conftest import make_tenant
from tests.helpers import (
    connect,
    headers_for,
    join_plan,
    make_member,
    make_user,
    report_payment,
)

pytestmark = pytest.mark.asyncio
EVERYONE = Scope.all_centres()


@pytest.fixture
def sent(monkeypatch):
    messages: list[notification.Message] = []

    def send(batch):
        messages.extend(batch)
        return []

    for module in (notification, notifications):
        monkeypatch.setattr(module, "is_set_up", lambda: True)
    monkeypatch.setattr(notification, "_send", send)
    return messages


@pytest_asyncio.fixture
async def centre(db):
    return await make_tenant(db, slug="alerts", self_registration_enabled=True)


@pytest_asyncio.fixture
async def couple(db, centre):
    ravi = await make_member(db, centre, "male")
    anu = await make_member(db, centre, "female")
    await join_plan(db, ravi.user)
    return ravi, anu


@pytest_asyncio.fixture
async def staff(db, centre):
    return await make_user(db, centre, role=UserRole.ADMIN)


async def _add_device(db, user, token, locale=None):
    devices = PostgresUnitOfWork(db).devices(EVERYONE)
    await devices.register(
        user.id,
        token,
        platform="android",
        locale=locale,
        last_seen_at=datetime.now(UTC),
    )


def _seen(sent):
    return sorted((m.token, m.type, m.title) for m in sent)


async def _send_interest(client, sender, recipient):
    answer = await client.post(
        "/shortlists/",
        json={"to_profile_id": str(recipient.profile.id)},
        headers=sender.headers,
    )
    assert answer.status_code == 201, answer.text


async def test_an_interest_alerts_every_device_and_names_nobody(
    client, db, couple, sent
):
    ravi, anu = couple
    await _add_device(db, anu.user, "phone")
    await _add_device(db, anu.user, "tablet", locale="ta-IN")
    await _add_device(db, ravi.user, "his")
    await _send_interest(client, ravi, anu)
    assert _seen(sent) == [
        ("phone", "interest_received", "You have a new interest"),
        ("tablet", "interest_received", notification.INTEREST_RECEIVED.tamil),
    ]
    # Nothing else could tell a bystander, or Google, whom it is about.
    assert all(m.data == {} and m.body is None for m in sent)


@pytest.mark.parametrize(
    ("answer", "alerts"), [("accepted", ["interest_accepted"]), ("rejected", [])]
)
async def test_only_an_accepted_interest_alerts_the_sender(
    client, db, couple, sent, answer, alerts
):
    ravi, anu = couple
    await _add_device(db, ravi.user, "his")
    entry = await connect(db, ravi, anu, ShortlistStatus.SHORTLISTED)
    await client.patch(
        f"/shortlists/{entry.id}", json={"status": answer}, headers=anu.headers
    )
    assert [m.type for m in sent] == alerts


@pytest.mark.parametrize(
    ("path", "body", "kind"),
    [
        ("approve", None, "profile_approved"),
        ("decline", {"reason": "Wrong photo"}, "profile_declined"),
    ],
)
async def test_the_centres_decision_alerts_the_person(
    client, db, centre, staff, sent, path, body, kind
):
    person = await make_member(db, centre, status=ProfileStatus.PENDING)
    await _add_device(db, person.user, "phone")
    answer = await client.post(
        f"/profiles/{person.profile.id}/{path}", json=body, headers=headers_for(staff)
    )
    assert answer.status_code == 200, answer.text
    assert [(m.token, m.type) for m in sent] == [("phone", kind)]
    assert "Wrong photo" not in str(sent)


@pytest.mark.parametrize(
    "path, kind", [("confirm", "plan_started"), ("refuse", "payment_not_found")]
)
async def test_a_payment_alerts_the_staff_and_then_the_member(
    client, db, centre, staff, sent, path, kind
):
    member = await make_member(db, centre)
    await _add_device(db, member.user, "phone")
    await _add_device(db, staff, "desk")
    plan = (await report_payment(db, await make_user(db, centre))).plan_template_id
    body = {"plan_template_id": str(plan), "reference": "432100001234"}
    claim = await client.post("/payments", json=body, headers=member.headers)
    assert claim.status_code == 201, claim.text
    url = f"/payments/{claim.json()['id']}/{path}"
    answer = await client.post(url, json={}, headers=headers_for(staff))
    assert answer.status_code == 200, answer.text
    assert [(m.token, m.type) for m in sent] == [
        ("desk", "payment_waiting"),
        ("phone", kind),
    ]


async def test_joining_and_asking_again_alert_the_staff_of_that_centre(
    client, db, centre, staff, couple, sent
):
    elsewhere = await make_user(db, await make_tenant(db), role=UserRole.ADMIN)
    for user, token in ((staff, "desk"), (elsewhere, "other"), (couple[0].user, "his")):
        await _add_device(db, user, token)
    joined = await client.post(
        "/public/register/alerts",
        json={
            "full_name": "Banu",
            "email": "banu@example.com",
            "password": "Test@1234",
            "gender": "female",
        },
    )
    assert joined.status_code == 201, joined.text
    assert [(m.token, m.type) for m in sent] == [("desk", "member_waiting")]
    assert "Banu" not in str(sent)

    sent.clear()
    declined = await make_member(db, centre, status=ProfileStatus.DECLINED)
    for _ in range(2):  # the second changes nothing
        await client.post("/profiles/me/request-approval", headers=declined.headers)
    assert [(m.token, m.type) for m in sent] == [("desk", "member_waiting")]


async def test_a_report_alerts_the_staff_only(client, db, staff, couple, sent):
    ravi, anu = couple
    await _add_device(db, staff, "desk")
    await _add_device(db, anu.user, "hers")
    answer = await client.post(
        "/safety/reports",
        json={"profile_id": str(anu.profile.id), "reason": "other", "details": "Rude"},
        headers=ravi.headers,
    )
    assert answer.status_code == 201, answer.text
    assert [(m.token, m.type) for m in sent] == [("desk", "report_received")]
    assert "Rude" not in str(sent)


# ── Choices ───────────────────────────────────────────────────────────────────
async def test_a_kind_that_is_switched_off_does_not_arrive(client, db, couple, sent):
    ravi, anu = couple
    await _add_device(db, anu.user, "phone")
    url, headers = "/notifications/choices", anu.headers
    everything = {
        "interest_received": True,
        "interest_accepted": True,
        "plan": True,
        "approval": True,
        "announcement": True,
    }
    assert (await client.get(url, headers=headers)).json() == everything

    changed = await client.patch(
        url, json={"interest_received": False}, headers=headers
    )
    assert changed.json() == {**everything, "interest_received": False}
    assert (await client.get(url, headers=headers)).json() == changed.json()
    await _send_interest(client, ravi, anu)
    assert sent == []

    changed = await client.patch(url, json={"interest_received": True}, headers=headers)
    assert changed.json() == everything


async def _another(db, member):
    centre = await db.get(Tenant, member.user.tenant_id)
    return await make_member(db, centre, "female")


async def test_staff_have_their_own_kinds(client, staff):
    headers = headers_for(staff)
    choices = (await client.get("/notifications/choices", headers=headers)).json()
    assert choices == {
        "new_member": True,
        "report": True,
        "payment": True,
        "announcement": True,
    }
    for wrong in ({"plan": False}, {"unknown": False}):
        answer = await client.patch(
            "/notifications/choices", json=wrong, headers=headers
        )
        assert answer.status_code == 422


# ── Announcements ─────────────────────────────────────────────────────────────
WORDS = {"title": "Meeting on Sunday", "body": "At 10 in the hall."}


async def test_an_announcement_reaches_approved_members(
    client, db, centre, staff, couple, sent
):
    ravi, anu = couple
    waiting = await make_member(db, centre, status=ProfileStatus.PENDING)
    for user, token in (
        (ravi.user, "his"),
        (anu.user, "hers"),
        (waiting.user, "waiting"),
        (staff, "desk"),
    ):
        await _add_device(db, user, token)
    anu.user.muted_alerts = ["announcement"]
    await db.flush()
    url = "/notifications/announcements"

    added = await client.post(url, json=WORDS, headers=headers_for(staff))
    assert added.status_code == 201, added.text
    assert [(m.token, m.type, m.title, m.body) for m in sent] == [
        ("his", "announcement", WORDS["title"], WORDS["body"])
    ]
    # It can still be read without the alert.
    page = (await client.get(url, headers=anu.headers)).json()
    assert (page["items"], page["total"]) == ([added.json()], 1)
    refused = await client.get(url, headers=waiting.headers)
    assert (refused.status_code, refused.json()["code"]) == (403, "not_approved")

    one = f"{url}/{added.json()['id']}"
    assert (await client.delete(one, headers=ravi.headers)).status_code == 403
    assert (await client.delete(one, headers=headers_for(staff))).status_code == 204
    assert (await client.get(url, headers=ravi.headers)).json()["total"] == 0


async def test_announcements_are_kept_without_firebase(client, staff, couple):
    url = "/notifications/announcements"
    added = await client.post(url, json=WORDS, headers=headers_for(staff))
    assert added.status_code == 201
    assert (await client.get(url, headers=couple[0].headers)).json()["total"] == 1


async def test_who_can_announce_what(client, db, staff, couple):
    url = "/notifications/announcements"
    platform = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    for headers, words, expected in (
        (couple[0].headers, WORDS, 403),
        (platform, WORDS, 403),
        (headers_for(staff), {**WORDS, "title": "  "}, 422),
        (headers_for(staff), {**WORDS, "body": "x" * 1001}, 422),
    ):
        answer = await client.post(url, json=words, headers=headers)
        assert answer.status_code == expected, answer.text


# ── Signing out ───────────────────────────────────────────────────────────────
async def test_a_signed_out_phone_shows_nothing(client, db, couple, sent):
    ravi, anu = couple
    await _add_device(db, anu.user, "phone")
    login = await client.post(
        "/auth/login", json={"email": anu.user.email, "password": "Test@1234"}
    )
    await client.post(
        "/auth/logout",
        json={"refresh_token": login.json()["refresh_token"], "device_token": "phone"},
    )
    await _send_interest(client, ravi, anu)
    assert sent == []


async def test_a_new_password_signs_out_every_phone(client, db, couple, sent):
    ravi, anu = couple
    anu.user.phone = "+919876500001"
    await db.flush()
    await _add_device(db, anu.user, "stolen")
    reset = await client.post(
        "/auth/forgot-password-phone",
        json={"phone": anu.user.phone, "phone_firebase_token": "dev"},
    )
    answer = await client.post(
        "/auth/reset-password",
        json={"token": reset.json()["reset_token"], "new_password": "New@12345"},
    )
    assert answer.status_code == 204, answer.text
    await _send_interest(client, ravi, anu)
    assert sent == []


# ── Failures ──────────────────────────────────────────────────────────────────
async def test_the_action_counts_even_if_its_alert_fails(
    client, db, couple, sent, monkeypatch
):
    ravi, anu = couple
    await _add_device(db, anu.user, "phone")

    def fail(batch):
        raise RuntimeError("Google is away")

    monkeypatch.setattr(notification, "_send", fail)
    await _send_interest(client, ravi, anu)

    async def fail_to_read(*_):
        raise RuntimeError("The database is away")

    monkeypatch.setattr(notification, "push_targets", fail_to_read)
    await _send_interest(client, ravi, await _another(db, anu))


async def test_nothing_is_read_or_sent_without_firebase(
    client, db, couple, monkeypatch, staff
):
    async def never(*_):
        raise AssertionError("Each read costs money on Data Store")

    monkeypatch.setattr(notification, "push_targets", never)
    await notification.alert_people(None, None, notification.PLAN_ENDED, [staff])
    answer = await client.post(
        "/notifications/enqueue",
        json={"user_id": str(couple[0].user.id), "title": "Hi", "body": "There"},
        headers=headers_for(staff),
    )
    assert answer.status_code == 503


async def test_firebase_gets_each_message_and_names_devices_that_are_gone(monkeypatch):
    given = []

    class Answer:
        def __init__(self, exception=None):
            self.exception = exception

    def send_each(messages, app):
        given.extend(messages)
        errors = [None, messaging.UnregisteredError("gone"), RuntimeError("busy")]
        return type("Batch", (), {"responses": [Answer(e) for e in errors]})

    monkeypatch.setattr(notification, "_get_app", lambda: "app")
    monkeypatch.setattr(messaging, "send_each", send_each)
    batch = [
        notification.Message(None, token, "plan_ended", "Title")
        for token in ("a", "b", "c")
    ]
    assert notification._send(batch) == [batch[1]]
    assert [m.token for m in given] == ["a", "b", "c"]
    assert given[0].data == {"type": "plan_ended"}
    assert given[0].notification.title == "Title"
    assert given[0].android.priority == "high"


async def test_it_is_set_up_by_the_service_account(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_JSON", "")
    assert not notification.is_set_up()
    monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_JSON", "{}")
    assert notification.is_set_up()
