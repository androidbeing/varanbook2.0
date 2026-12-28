"""A horoscope is made only with consent, from the saved birth details."""

import json
from datetime import date, time

import httpx
import pytest
import pytest_asyncio

from app.middleware.rate_limit import limiter
from app.routers import horoscope as router
from app.services import horoscope
from tests.conftest import make_tenant
from tests.helpers import make_member

pytestmark = pytest.mark.asyncio
URL = "/profiles/me/horoscope"
AGREED = {"consent": True}
BIRTH = {
    "date_of_birth": date(1998, 4, 2),
    "time_of_birth": time(6, 5),
    "birth_place": "Madurai, Tamil Nadu",
    "father_name": "Mani",
}


class Outside:
    """The two outside services, and our own file storage."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.saved: dict[str, bytes] = {}
        self.places: list[dict] = [{"lat": "9.92", "lon": "78.11"}]
        self.pdf = httpx.Response(200, content=b"%PDF-1.7 horoscope")

    def answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.method == "GET":
            return httpx.Response(200, json=self.places)
        return self.pdf

    def put_object(self, key: str, body: bytes, content_type: str) -> None:
        self.saved[key] = body


@pytest.fixture(autouse=True)
def outside(monkeypatch):
    services = Outside()
    monkeypatch.setattr(
        horoscope,
        "_client",
        lambda: httpx.AsyncClient(transport=httpx.MockTransport(services.answer)),
    )
    monkeypatch.setattr(router._s3, "put_object", services.put_object)
    limiter.reset()
    return services


@pytest_asyncio.fixture
async def ravi(db):
    centre = await make_tenant(db)
    return await make_member(db, centre, "male", {"full_name": "Ravi"}, **BIRTH)


async def test_it_is_made_from_the_saved_details(client, ravi, outside):
    answer = await client.post(URL, json=AGREED, headers=ravi.headers)
    assert answer.status_code == 200, answer.text
    key = answer.json()["horoscope_key"]
    assert key.startswith(f"horoscope/{ravi.user.tenant_id}/")
    assert outside.saved == {key: b"%PDF-1.7 horoscope"}
    # Nobody else sees it because of this.
    assert answer.json()["horoscope_visible"] is False

    place, made = outside.requests
    assert dict(place.url.params) == {
        "q": "Madurai, Tamil Nadu",
        "format": "json",
        "limit": "1",
    }
    assert json.loads(made.content) == {
        "birth_data": {
            "full_name": "Ravi",
            "father_name": "Mani",
            "mother_name": "",
            "latitude": 9.92,
            "longitude": 78.11,
            "date_of_birth": "1998-04-02",
            "time_of_birth": "06:05:00",
        }
    }


@pytest.mark.parametrize("body", [{}, {"consent": False}, {"consent": None}])
async def test_nothing_leaves_without_consent(client, ravi, outside, body):
    answer = await client.post(URL, json=body, headers=ravi.headers)
    assert answer.status_code == 422
    assert outside.requests == []


@pytest.mark.parametrize("missing", ["date_of_birth", "time_of_birth", "birth_place"])
async def test_the_birth_details_come_first(client, db, ravi, outside, missing):
    setattr(ravi.profile, missing, None)
    await db.flush()
    answer = await client.post(URL, json=AGREED, headers=ravi.headers)
    assert (answer.status_code, answer.json()["code"]) == (422, "birth_details_missing")
    assert outside.requests == []


async def test_an_unknown_place(client, ravi, outside):
    outside.places = []
    answer = await client.post(URL, json=AGREED, headers=ravi.headers)
    assert (answer.status_code, answer.json()["code"]) == (422, "place_not_found")
    assert len(outside.requests) == 1


@pytest.mark.parametrize(
    "broken",
    [
        httpx.Response(500, text="Madurai"),
        httpx.Response(200, text="<html>Down for maintenance</html>"),
        httpx.Response(200, content=b"%PDF" + b"x" * horoscope.MOST_BYTES),
    ],
    ids=["error", "not a PDF", "too large"],
)
async def test_the_old_horoscope_stays_if_the_service_fails(
    client, db, ravi, outside, capsys, broken
):
    ravi.profile.horoscope_key = "horoscope/old.pdf"
    await db.flush()
    outside.pdf = broken
    answer = await client.post(URL, json=AGREED, headers=ravi.headers)
    assert (answer.status_code, answer.json()["code"]) == (502, "horoscope_unavailable")
    assert outside.saved == {}
    await db.refresh(ravi.profile)
    assert ravi.profile.horoscope_key == "horoscope/old.pdf"
    printed = capsys.readouterr().out
    assert "horoscope_failed" in printed and "Madurai" not in printed


async def test_it_may_not_be_saved(client, ravi, outside, monkeypatch):
    def fail(*_):
        raise RuntimeError("The file service is away")

    monkeypatch.setattr(router._s3, "put_object", fail)
    answer = await client.post(URL, json=AGREED, headers=ravi.headers)
    assert (answer.status_code, answer.json()["code"]) == (502, "horoscope_unavailable")
