"""Registering a centre's logo and payment code after they are uploaded."""

import pytest
from sqlalchemy import select

from app.middleware.tenant import TenantMiddleware
from app.models.tenant import Tenant
from app.models.user import UserRole
from tests.conftest import make_tenant, make_user
from tests.helpers import headers_for, make_admin

pytestmark = pytest.mark.asyncio

KINDS = [
    ("/files/tenant/logo", "tenant_logo", "logo_key"),
    ("/files/tenant/upi-qr", "upi_qr", "upi_qr_key"),
]


@pytest.fixture(autouse=True)
def centre_from_header(db, monkeypatch: pytest.MonkeyPatch):
    """The middleware reads the centre with a connection of its own."""

    async def _fetch(_self, tenant_id):
        row = await db.execute(
            select(Tenant.id, Tenant.slug).where(Tenant.id == tenant_id)
        )
        return Tenant(**row.one()._mapping)

    monkeypatch.setattr(TenantMiddleware, "_fetch_by_id", _fetch)


async def _saved(db, centre: Tenant, field: str) -> str | None:
    await db.refresh(centre)
    return getattr(centre, field)


@pytest.mark.parametrize("url, purpose, field", KINDS)
async def test_staff_set_their_own_centres_branding(client, db, url, purpose, field):
    centre, other = await make_tenant(db), await make_tenant(db)
    staff = await make_admin(db, centre)
    key = f"{purpose}/{centre.id}/2026/a.png"
    for headers in (staff, {**staff, "X-Tenant-ID": str(other.id)}):
        saved = await client.patch(url, params={"object_key": key}, headers=headers)
        assert saved.status_code == 204, saved.text
        assert await _saved(db, centre, field) == key
        assert await _saved(db, other, field) is None


@pytest.mark.parametrize("url, purpose, field", KINDS)
async def test_platform_admin_chooses_the_centre(client, db, url, purpose, field):
    centre = await make_tenant(db)
    platform = headers_for(await make_user(db, None, role=UserRole.SUPER_ADMIN))
    params = {"object_key": f"{purpose}/{centre.id}/2026/a.png"}
    without = await client.patch(url, params=params, headers=platform)
    assert without.status_code == 400
    headers = {**platform, "X-Tenant-ID": str(centre.id)}
    saved = await client.patch(url, params=params, headers=headers)
    assert saved.status_code == 204
    assert await _saved(db, centre, field) == params["object_key"]


@pytest.mark.parametrize("url, purpose, field", KINDS)
async def test_only_files_uploaded_for_this_are_accepted(
    client, db, url, purpose, field
):
    centre, other = await make_tenant(db), await make_tenant(db)
    headers = {**await make_admin(db, centre), "X-Tenant-ID": str(centre.id)}
    for key in (
        f"profile_photo/{centre.id}/2026/a.png",
        f"{purpose}/{other.id}/2026/a.png",
    ):
        refused = await client.patch(url, params={"object_key": key}, headers=headers)
        assert refused.status_code == 400
    assert await _saved(db, centre, field) is None
