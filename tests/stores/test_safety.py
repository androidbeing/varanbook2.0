"""What every version of SafetyStore, DeviceStore and ActivityStore must do."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.models.audit_log import AuditLog
from app.models.membership_plan import MemberSubscription
from app.models.partner_preference import PartnerPreference
from app.models.profile import Profile
from app.models.refresh_token import RefreshToken
from app.models.safety import MemberBlock, MemberReport, UserDevice
from app.models.shortlist import Shortlist
from app.models.user import User, UserRole
from app.services.account_deletion import erase_due_accounts, request_deletion
from app.services.devices import push_targets
from app.stores import NotUnique, Scope, UnitOfWork
from tests.stores.builders import (
    add_account,
    add_block,
    add_centre,
    add_interest,
    add_membership,
    add_plan,
    add_profile,
    add_session,
    count_rows,
)

pytestmark = pytest.mark.asyncio

EVERYONE = Scope.all_centres()
NOW = datetime.now(UTC).replace(microsecond=0)
PHONE = {"platform": "android", "last_seen_at": NOW}


# ── Blocks ────────────────────────────────────────────────────────────────────
async def test_blocks(uow: UnitOfWork):
    centre = await add_centre(uow)
    me, anu, leaving = [
        await add_profile(uow, centre, name) for name in ("Me", "Anu", "Leaving")
    ]
    safety = uow.safety(Scope.centre(centre.id))
    await add_block(uow, me, anu)
    await add_block(uow, me, leaving)
    await uow.accounts(EVERYONE).update(leaving.user, deletion_requested_at=NOW)

    [(block, profile)] = await safety.list_blocks(me.user_id)
    assert (profile.id, profile.user.full_name) == (anu.id, "Anu")
    assert block.created_at
    assert (await safety.find_block(me.user_id, anu.user_id)).id == block.id
    # A block has a direction.
    assert await safety.find_block(anu.user_id, me.user_id) is None
    await safety.remove_block(anu.user_id, me.user_id)
    assert len(await safety.list_blocks(me.user_id)) == 1
    await safety.remove_block(me.user_id, anu.user_id)
    assert await safety.list_blocks(me.user_id) == []


async def test_a_repeated_block_is_refused(uow: UnitOfWork):
    centre = await add_centre(uow)
    me, anu = await add_profile(uow, centre), await add_profile(uow, centre)
    await add_block(uow, me, anu)
    with pytest.raises(NotUnique):
        async with uow.savepoint():
            await add_block(uow, me, anu)
    assert await count_rows(uow, MemberBlock) == 1


# ── Reports ───────────────────────────────────────────────────────────────────
async def test_reports(uow: UnitOfWork):
    centre = await add_centre(uow)
    one, two = await add_account(uow, centre), await add_account(uow, centre)
    safety = uow.safety(Scope.centre(centre.id))
    made = [
        await safety.add_report(
            tenant_id=centre.id,
            reporter_user_id=one.id,
            reported_user_id=two.id,
            reason="other",
            status="open",
            created_at=NOW - timedelta(days=days),
        )
        for days in (5, 3, 0)
    ]

    async def found(page=1, page_size=9, **filters) -> tuple[list, int]:
        reports, total = await safety.page_reports(
            page=page, page_size=page_size, **filters
        )
        return [r.id for r in reports], total

    oldest, older, newest = (report.id for report in made)
    assert await found() == ([newest, older, oldest], 3)
    assert await found(page=2, page_size=2) == ([oldest], 3)
    limit = NOW - timedelta(days=2)
    assert await found(created_before=limit) == ([older, oldest], 2)

    changed = await safety.update_report(
        made[0], status="resolved", resolution_note="Spoke", resolved_at=NOW
    )
    assert (changed.status, changed.resolution_note) == ("resolved", "Spoke")
    assert (await safety.get_report(oldest)).status == "resolved"
    assert await found(status="open", created_before=limit) == ([older], 1)
    assert await safety.get_report(uuid.uuid4()) is None


async def test_names(uow: UnitOfWork):
    centre = await add_centre(uow)
    one = await add_account(uow, centre, full_name="Anu")
    accounts = uow.accounts(Scope.centre(centre.id))
    assert await accounts.get_names({one.id, uuid.uuid4()}) == {one.id: "Anu"}
    assert await accounts.get_names([]) == {}


# ── Devices ───────────────────────────────────────────────────────────────────
async def test_a_device_belongs_to_the_last_account(uow: UnitOfWork):
    centre = await add_centre(uow)
    one = await add_account(uow, centre, fcm_token="shared")
    two = await add_account(uow, centre)
    devices = uow.devices(EVERYONE)
    first = await devices.register(one.id, "shared", **PHONE, app_version="1")
    assert (await uow.accounts(EVERYONE).get(one.id)).fcm_token is None
    second = await devices.register(two.id, "shared", **PHONE, app_version="2")
    assert first.id == second.id
    [device] = await devices.list_for([one.id, two.id])
    assert (device.user_id, device.app_version) == (two.id, "2")

    await devices.forget(one.id, "shared")
    assert len(await devices.list_for([two.id])) == 1
    await devices.forget(two.id, "shared")
    assert await devices.list_for([two.id]) == []


async def test_where_notifications_go(uow: UnitOfWork):
    centre = await add_centre(uow)
    one = await add_account(uow, centre, fcm_token="old website")
    closed = await add_account(uow, centre, fcm_token="closed", is_active=False)
    devices = uow.devices(EVERYONE)
    await devices.register(one.id, "x" * 512, **PHONE)
    await devices.register(closed.id, "closed phone", **PHONE)
    targets = await push_targets(uow, [one, closed])
    assert sorted(t[:2] for t in targets) == [
        (one.id, "old website"),
        (one.id, "x" * 512),
    ]
    await devices.forget_all(one.id)
    one = await uow.accounts(EVERYONE).get(one.id)
    assert await push_targets(uow, [one]) == []


# ── Account deletion ──────────────────────────────────────────────────────────
class Files:
    def __init__(self) -> None:
        self.deleted: list[str] = []
        self.broken: str | None = None

    def delete_object(self, key: str) -> None:
        if key == self.broken:
            raise RuntimeError("The file service is away")
        self.deleted.append(key)


async def test_deletion_hides_and_signs_out_at_once(uow: UnitOfWork):
    centre = await add_centre(uow)
    me, other = await add_profile(uow, centre), await add_profile(uow, centre)
    await add_session(uow, me.user, "hash")
    await uow.devices(EVERYONE).register(me.user_id, "phone", **PHONE)

    await request_deletion(uow, me.user)
    assert await uow.accounts(EVERYONE).find_session("hash") is None
    assert await uow.devices(EVERYONE).list_for([me.user_id]) == []
    profiles = uow.profiles(Scope.centre(centre.id))
    assert (await profiles.browse(other.user, page=1, page_size=9))[1] == 0
    # Not erased before its time.
    assert await erase_due_accounts(uow, Files()) == 0


async def test_erasing_accounts(uow: UnitOfWork):
    centre, plan = await add_centre(uow), await add_plan(uow)
    kept, paid, unpaid, postponed = [
        await add_profile(uow, centre, name, {"avatar_key": name})
        for name in ("Kept", "Paid", "Unpaid", "Postponed")
    ]
    for leaving in (paid, unpaid, postponed):
        await add_interest(uow, leaving, kept)
        await add_interest(uow, kept, leaving)
        await add_block(uow, leaving, kept)
        await add_session(uow, leaving.user, f"hash {leaving.id}")
        await uow.safety(Scope.centre(centre.id)).add_report(
            tenant_id=centre.id,
            reporter_user_id=leaving.user_id,
            reported_user_id=kept.user_id,
            reason="other",
            status="open",
        )
        await uow.profiles(EVERYONE).save_preference(leaving, age_min=25)
        await uow.accounts(EVERYONE).update(
            leaving.user,
            is_active=False,
            deletion_requested_at=NOW - timedelta(days=31),
        )
    await add_membership(uow, paid.user, plan, notes="Paid by Ravi, 98765")
    ids = [paid.user_id, unpaid.user_id, postponed.user_id]

    files = Files()
    files.broken = "Postponed"
    assert await erase_due_accounts(uow, files) == 2
    assert sorted(files.deleted) == ["Paid", "Unpaid"]

    accounts = uow.accounts(EVERYONE)
    paid_now, unpaid_now, postponed_now = [await accounts.get(i) for i in ids]
    assert unpaid_now is None
    assert (paid_now.full_name, paid_now.email) == ("Deleted member", None)
    assert paid_now.erased_at
    assert postponed_now.full_name == "Postponed"
    for model, left in (
        (User, 3),
        (Profile, 2),
        (PartnerPreference, 1),
        (Shortlist, 2),
        (MemberBlock, 1),
        (RefreshToken, 1),
        (UserDevice, 0),
        (MemberSubscription, 1),
        (MemberReport, 3),  # the centre keeps these
    ):
        assert await count_rows(uow, model) == left, model
    [membership], _ = await uow.plans(Scope.centre(centre.id)).page_memberships(
        page=1, page_size=9
    )
    assert membership.notes is None

    files.broken = None
    assert await erase_due_accounts(uow, files) == 1
    assert await erase_due_accounts(uow, files) == 0


async def test_an_account_that_fails_midway_is_left_as_it_was(
    uow: UnitOfWork, monkeypatch: pytest.MonkeyPatch
):
    centre = await add_centre(uow)
    leaving, other = await add_profile(uow, centre), await add_profile(uow, centre)
    await add_interest(uow, leaving, other)
    await uow.accounts(EVERYONE).update(
        leaving.user, deletion_requested_at=NOW - timedelta(days=31)
    )

    async def _fail(*_):
        raise RuntimeError("The database is away")

    with monkeypatch.context() as broken:
        broken.setattr(type(uow.plans(EVERYONE)), "clear_notes", _fail)
        assert await erase_due_accounts(uow, Files()) == 0
    assert await count_rows(uow, Shortlist) == 1
    assert await uow.profiles(EVERYONE).get(leaving.id)
    assert await erase_due_accounts(uow, Files()) == 1
    assert await count_rows(uow, Shortlist) == 0


# ── Activity ──────────────────────────────────────────────────────────────────
async def test_activity(uow: UnitOfWork):
    centre = await add_centre(uow)
    staff = await add_account(uow, centre, role=UserRole.ADMIN)
    await uow.activity(EVERYONE).add(action="post:/auth/login", status_code=401)
    await uow.activity(Scope.centre(centre.id)).add(
        tenant_id=centre.id,
        user_id=staff.id,
        action="patch:/profiles",
        payload={"duration_ms": 12},
    )
    assert await count_rows(uow, AuditLog) == 2


async def test_activity_is_paged_from_the_newest(uow: UnitOfWork):
    one, two = await add_centre(uow), await add_centre(uow)
    activity = uow.activity(EVERYONE)
    now = datetime.now(UTC).replace(microsecond=0)
    for days, centre, action in (
        (9, one, "a"),
        (3, one, "b"),
        (2, two, "a"),
        (1, one, "a"),
        (0, one, "post:/x"),
    ):
        await activity.add(
            tenant_id=centre.id,
            action=action,
            payload={"days": days},
            created_at=now - timedelta(days=days),
        )

    async def days(since: int, page: int = 1, **more) -> tuple[list[int], int]:
        found, total = await activity.page(
            ["a", "b"],
            since=now - timedelta(days=since),
            page=page,
            page_size=2,
            **more,
        )
        return [row.payload["days"] for row in found], total

    assert await days(7) == ([1, 2], 3)
    assert await days(7, page=2) == ([3], 3)
    assert await days(30, centre_id=one.id) == ([1, 3], 3)
