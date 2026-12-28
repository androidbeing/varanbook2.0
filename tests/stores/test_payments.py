"""Payments that members report, in both databases."""

import pytest

from app.models.payment import PaymentClaim, PaymentStatus
from app.stores import NotUnique, Scope, UnitOfWork
from tests.stores.builders import (
    add_account,
    add_centre,
    add_claim,
    add_plan,
    count_rows,
)

pytestmark = pytest.mark.asyncio


async def test_a_member_waits_for_one_payment_at_a_time(uow: UnitOfWork):
    centre, plan = await add_centre(uow), await add_plan(uow)
    arun, naveen = [await add_account(uow, centre) for _ in range(2)]
    payments = uow.payments(Scope.centre(centre.id))
    first = await add_claim(uow, arun, plan, reference="432100001234")
    await add_claim(uow, naveen, plan)
    with pytest.raises(NotUnique):
        async with uow.savepoint():
            await add_claim(uow, arun, plan)

    first = await payments.get(first.id)
    assert first.price_inr == plan.base_price_inr
    refused = await payments.decide(first, status=PaymentStatus.REFUSED, note="None")
    assert (refused.status, refused.note) == (PaymentStatus.REFUSED, "None")
    assert await payments.decide(first, status=PaymentStatus.CONFIRMED) is None
    second = await add_claim(uow, arun, plan)
    assert {c.id for c in await payments.list_of(arun.id)} == {first.id, second.id}


async def test_the_waiting_ones_by_page(uow: UnitOfWork):
    centre, plan = await add_centre(uow), await add_plan(uow)
    payments = uow.payments(Scope.centre(centre.id))
    claims = [
        await add_claim(uow, await add_account(uow, centre), plan) for _ in range(3)
    ]
    await payments.decide(claims[0], status=PaymentStatus.CONFIRMED)
    seen = []
    for page in (1, 2, 3):
        found, total = await payments.page_waiting(page=page, page_size=1)
        assert total == 2
        seen += [claim.id for claim in found]
    assert sorted(seen) == sorted(claim.id for claim in claims[1:])


async def test_the_same_reference_and_proof(uow: UnitOfWork):
    centre, plan = await add_centre(uow), await add_plan(uow)
    payments = uow.payments(Scope.centre(centre.id))
    one, two, three, four = [
        await add_claim(uow, await add_account(uow, centre), plan, **fields)
        for fields in (
            {"reference": "432100001234", "proof_key": "one"},
            {"reference": "432100001234"},
            {"proof_key": "three"},
            {"proof_key": "four"},
        )
    ]
    assert [c.id for c in await payments.list_like(one)] == [two.id]
    assert await payments.list_like(three) == []  # neither has a reference
    assert await payments.is_proof("four")
    assert not await payments.is_proof("five")

    await uow.payments(Scope.all_centres()).remove_all_of(four.user_id)
    assert not await payments.is_proof("four")
    assert await count_rows(uow, PaymentClaim) == 3
