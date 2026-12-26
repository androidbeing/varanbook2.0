"""
services/horoscope.py – Horoscopes made by outside services.

A birth place goes to OpenStreetMap, which finds it on the map. The birth details
and the names printed on the horoscope go to the horoscope service. Call this only
after the member has agreed to that. Errors never repeat those details.
"""

from datetime import date, time

import httpx
import structlog

from app.config import get_settings

log = structlog.get_logger(__name__)

TIMEOUT = httpx.Timeout(30, connect=5)
MOST_BYTES = 10 * 1024 * 1024


class PlaceNotFound(Exception):
    pass


class ServiceUnavailable(Exception):
    pass


def _client() -> httpx.AsyncClient:
    # OpenStreetMap refuses programs that do not say who they are.
    return httpx.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": "Varanbook/2.0"})


async def _find(client: httpx.AsyncClient, place: str) -> tuple[float, float]:
    answer = await client.get(
        get_settings().PLACE_SEARCH_URL,
        params={"q": place, "format": "json", "limit": 1},
    )
    answer.raise_for_status()
    found = answer.json()
    if not found:
        raise PlaceNotFound
    return float(found[0]["lat"]), float(found[0]["lon"])


async def create_horoscope(
    *,
    full_name: str,
    father_name: str | None,
    mother_name: str | None,
    born_on: date,
    born_at: time,
    birth_place: str,
) -> bytes:
    """Return a PDF. Raises PlaceNotFound or ServiceUnavailable."""
    try:
        async with _client() as client:
            latitude, longitude = await _find(client, birth_place)
            answer = await client.post(
                get_settings().HOROSCOPE_API_URL,
                json={
                    "birth_data": {
                        "full_name": full_name,
                        "father_name": father_name or "",
                        "mother_name": mother_name or "",
                        "latitude": latitude,
                        "longitude": longitude,
                        "date_of_birth": born_on.isoformat(),
                        "time_of_birth": born_at.strftime("%H:%M:%S"),
                    }
                },
            )
            answer.raise_for_status()
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        # Not the error's own text, as an address in it can hold the birth place.
        log.warning("horoscope_failed", reason=type(exc).__name__)
        raise ServiceUnavailable from None
    pdf = answer.content
    if not pdf.startswith(b"%PDF") or len(pdf) > MOST_BYTES:
        log.warning("horoscope_failed", reason="not a usable PDF")
        raise ServiceUnavailable
    return pdf
