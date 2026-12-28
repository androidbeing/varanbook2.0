"""What every version of PlanStore must do, and the jobs that depend on it."""

import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from app.models.membership_plan import SubscriptionStatus
from app.services import membership_jobs, notification
from app.services.email import EmailService
from app.stores import NotUnique, Scope, UnitOfWork
from tests.stores.builders import (
    add_account,
    add_centre,
    add_membership,
    add_plan,
)

pytestmark = pytest.mark.asyncio

ACTIVE, EXPIRED = SubscriptionStatus.ACTIVE, SubscriptionStatus.EXPIRED


async def test_plans(uow: UnitOfWork):
    plans = uow.plans(Scope.all_centres())
    gold = await add_plan(uow, name="Gold", duration_months=6, sort_order=2)
    silver = await add_plan(uow, name="Silver", sort_order=1, features=["Browse"])
    assert str(gold.base_price_inr) == "999.50"
    assert [p.name for p in await plans.list_plans()] == ["Silver", "Gold"]
    assert (await plans.find_plan_lasting(6)).id == gold.id
    assert await plans.find_plan_lasting(12) is None

    await plans.update_plan(silver, is_active=False, base_price_inr=Decimal(500))
    assert [p.name for p in await plans.list_plans()] == ["Gold"]
    assert len(await plans.list_plans(include_inactive=True)) == 2
    found = await plans.get_plan(silver.id)
    assert (str(found.base_price_inr), found.features) == ("500.00", ["Browse"])
    assert await plans.get_plan(uuid.uuid4()) is None


async def test_plan_names_are_unique(uow: UnitOfWork):
    await add_plan(uow, name="Gold")
    with pytest.raises(NotUnique):
        await add_plan(uow, name="Gold")


async def test_a_plan_cannot_take_the_name_of_another(uow: UnitOfWork):
    await add_plan(uow, name="Gold")
    other = await add_plan(uow)
    with pytest.raises(NotUnique):
        await uow.plans(Scope.all_centres()).update_plan(other, name="Gold")


async def test_prices(uow: UnitOfWork):
    plans = uow.plans(Scope.centre((await add_centre(uow)).id))
    plan = await add_plan(uow)
    assert await plans.list_prices() == {}
    for price in (Decimal("450.25"), Decimal(0)):
        await plans.save_price(plan, price=price, is_active=True)
        assert await plans.list_prices() == {plan.id: price}
    await plans.save_price(plan, price=Decimal(0), is_active=False)
    assert await plans.list_prices() == {}


async def test_one_active_membership(uow: UnitOfWork):
    centre = await add_centre(uow)
    member, other = await add_account(uow, centre), await add_account(uow, centre)
    plan = await add_plan(uow, max_interests=7)
    plans = uow.plans(Scope.centre(centre.id))
    await add_membership(uow, member, plan, status=EXPIRED)
    created = await add_membership(uow, member, plan)
    assert (created.status, created.plan_template.name) == (ACTIVE, plan.name)
    assert str(created.price_paid_inr) == "999.50"

    found = await plans.find_active_membership(member)
    assert (found.id, found.plan_template.max_interests) == (created.id, 7)
    assert await plans.find_active_membership(other) is None
    with pytest.raises(NotUnique):
        await add_membership(uow, member, plan)


async def test_a_new_membership_can_follow_an_ended_one(uow: UnitOfWork):
    centre = await add_centre(uow)
    member, plan = await add_account(uow, centre), await add_plan(uow)
    plans = uow.plans(Scope.centre(centre.id))
    first = await add_membership(uow, member, plan)
    ended = await plans.update_membership(
        first, status=SubscriptionStatus.CANCELLED, notes="Moved away"
    )
    assert ended.plan_template.name == plan.name
    assert (await plans.get_membership(first.id)).notes == "Moved away"
    second = await add_membership(uow, member, plan)
    assert (await plans.find_active_membership(member)).id == second.id
    assert await plans.get_membership(uuid.uuid4()) is None


async def test_page_of_memberships(uow: UnitOfWork):
    centre, plan = await add_centre(uow), await add_plan(uow)
    ids = {}
    for name in ("Anu", "Banu", "Ravi"):
        member = await add_account(
            uow, centre, full_name=name, email=f"{name}@example.com".lower()
        )
        await add_membership(uow, member, plan)
        ids[name] = member.id
    await add_membership(uow, member, plan, status=EXPIRED)
    plans = uow.plans(Scope.centre(centre.id))

    async def found(page=1, page_size=9, **filters) -> tuple[list, int]:
        rows, total = await plans.page_memberships(
            page=page, page_size=page_size, **filters
        )
        assert all(row.plan_template.name == plan.name for row in rows)
        names = {account_id: name for name, account_id in ids.items()}
        return sorted(names[row.user_id] for row in rows), total

    assert await found() == (["Anu", "Banu", "Ravi", "Ravi"], 4)
    assert await found(statuses=[ACTIVE]) == (["Anu", "Banu", "Ravi"], 3)
    assert await found(account_id=ids["Anu"]) == (["Anu"], 1)
    assert await found(search="NU") == (["Anu", "Banu"], 2)
    assert await found(search="ravi@ex", statuses=[EXPIRED]) == (["Ravi"], 1)
    assert (await found(statuses=[ACTIVE, EXPIRED]))[1] == 4
    assert await found(search="nobody") == ([], 0)
    for filters, total in (({}, 4), ({"search": "example"}, 4)):
        sizes = [await found(page, 3, **filters) for page in (1, 2, 3)]
        assert [(len(rows), count) for rows, count in sizes] == [
            (3, total),
            (1, total),
            (0, total),
        ]


# ── Jobs ──────────────────────────────────────────────────────────────────────
@pytest.fixture
def emails(uow, monkeypatch: pytest.MonkeyPatch) -> list[tuple]:
    """Run the jobs on the test's data, and record their emails."""
    sent = []

    @asynccontextmanager
    async def _open():
        yield uow

    def record(kind: str):
        async def _send(to_email, plan_name, **_):
            sent.append((kind, to_email, plan_name))
            if to_email.startswith("broken"):
                raise OSError("The mail server is away")

        return _send

    monkeypatch.setattr(membership_jobs, "open_uow", _open)
    monkeypatch.setattr(EmailService, "send_subscription_expired", record("ended"))
    monkeypatch.setattr(
        EmailService, "send_subscription_expiry_warning", record("ending")
    )
    return sent


async def test_memberships_end_in_time(uow: UnitOfWork, emails):
    centre, plan = await add_centre(uow), await add_plan(uow, name="Gold")
    now, minute = datetime.now(UTC), timedelta(minutes=1)
    members = {}
    for name, expires_at, status in (
        ("broken", now - minute, ACTIVE),
        ("over", now - minute, ACTIVE),
        ("running", now + minute, ACTIVE),
        ("cancelled", now - minute, SubscriptionStatus.CANCELLED),
    ):
        members[name] = await add_account(uow, centre, email=f"{name}@example.com")
        await add_membership(
            uow, members[name], plan, expires_at=expires_at, status=status
        )
    by_phone = await add_account(uow, centre, email=None, phone="+919876500099")
    await add_membership(uow, by_phone, plan, expires_at=now - minute)

    await membership_jobs.end_overdue_memberships()
    expected = [("ended", f"{n}@example.com", "Gold") for n in ("broken", "over")]
    assert sorted(emails) == expected
    plans = uow.plans(Scope.centre(centre.id))
    assert await plans.find_active_membership(members["running"])
    for ended in (members["over"], by_phone):
        assert await plans.find_active_membership(ended) is None
    # They may join again.
    await add_membership(uow, members["over"], plan)

    await membership_jobs.end_overdue_memberships()
    assert len(emails) == 2


async def test_members_are_warned_once(uow: UnitOfWork, emails):
    centre, plan = await add_centre(uow), await add_plan(uow, name="Gold")
    now = datetime.now(UTC)
    for name, days in (("soon", 2), ("later", 4), ("over", -1)):
        member = await add_account(uow, centre, email=f"{name}@example.com")
        await add_membership(uow, member, plan, expires_at=now + timedelta(days=days))
    for _ in range(2):
        await membership_jobs.warn_of_ending_memberships()
    assert emails == [("ending", "soon@example.com", "Gold")]


async def test_members_are_alerted_about_their_plan(
    uow: UnitOfWork, emails, monkeypatch
):
    centre, plan = await add_centre(uow), await add_plan(uow)
    now, messages = datetime.now(UTC), []
    devices = uow.devices(Scope.all_centres())
    for name, days in (("over", -1), ("soon", 2), ("later", 9)):
        member = await add_account(uow, centre, email=f"{name}@example.com")
        await add_membership(uow, member, plan, expires_at=now + timedelta(days=days))
        await devices.register(member.id, name, platform="ios", last_seen_at=now)

    def send(batch):
        messages.extend((m.token, m.type) for m in batch)
        return batch  # each device is gone

    monkeypatch.setattr(membership_jobs, "is_set_up", lambda: True)
    monkeypatch.setattr(notification, "_send", send)
    monkeypatch.setattr(notification, "open_uow", membership_jobs.open_uow)
    await membership_jobs.end_overdue_memberships()
    await membership_jobs.warn_of_ending_memberships()
    assert messages == [("over", "plan_ended"), ("soon", "plan_ending")]
    people = await uow.accounts(Scope.all_centres()).list_active(centre.id)
    assert [d.token for d in await devices.list_for([p.id for p in people])] == [
        "later"
    ]


async def test_a_failed_job_runs_again(monkeypatch: pytest.MonkeyPatch):
    runs = []

    async def job():
        runs.append(1)
        if len(runs) == 1:
            raise OSError
        raise KeyboardInterrupt  # ends the test

    with pytest.raises(KeyboardInterrupt):
        await membership_jobs.repeat(job, timedelta(0))
    assert len(runs) == 2
