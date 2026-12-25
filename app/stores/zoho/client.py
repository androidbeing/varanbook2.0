"""
stores/zoho/client.py – Signed-in calls to Catalyst's REST API.

Only the India data centre is used, so members' data stays in India.
"""

import asyncio
import time
from functools import lru_cache
from typing import Any, Protocol

import httpx
import structlog

from app.config import get_settings
from app.stores.base import NotUnique, Unavailable

log = structlog.get_logger(__name__)

API_URL = "https://api.catalyst.zoho.in"
TOKEN_URL = "https://accounts.zoho.in/oauth/v2/token"

_TRIES = 4
_FIRST_WAIT = 0.3  # seconds, doubled each time
# A new connection takes three times as long as a call. Zoho keeps an unused one
# open for more than 20 seconds, and httpx only for 5 unless told otherwise.
_LIMITS = httpx.Limits(
    max_connections=100, max_keepalive_connections=20, keepalive_expiry=20
)
_BUSY = {"API_LIMIT_REACHED", "TOO_MANY_REQUESTS"}


class CatalystError(Exception):
    """Catalyst refused a call in a way that a retry will not fix."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(f"{status} {code}: {message}")
        self.status = status
        self.code = code


class Catalyst(Protocol):
    """What the stores need from a connection."""

    async def query(self, zcql: str) -> list[dict[str, Any]]: ...

    async def call(self, method: str, path: str, **options: Any) -> Any: ...


class CatalystClient:
    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str,
        refresh_token: str,
        project_id: str,
        environment: str,
        http: httpx.AsyncClient | None = None,
    ) -> None:
        self._sign_in = {
            "grant_type": "refresh_token",
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
        }
        self._base = f"{API_URL}/baas/v1/project/{project_id}"
        self._environment = environment
        self._http = http or httpx.AsyncClient(timeout=15, limits=_LIMITS)
        self._token = ""
        self._token_ends = 0.0
        self._token_lock = asyncio.Lock()

    async def close(self) -> None:
        await self._http.aclose()

    async def query(self, zcql: str) -> list[dict[str, Any]]:
        """Run one ZCQL statement. Each row is keyed by its table's name."""
        data = await self.call(
            "POST",
            "/query",
            json={"query": zcql},
            headers={"Accept": "application/vnd.catalyst.v2+zcql"},
        )
        return data or []

    async def call(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        repeatable: bool = True,
    ) -> Any:
        """
        Call the project's API and return the answer's `data`.

        Calls that Catalyst turned away are sent again. A call that may have been
        carried out is sent again only if it is `repeatable`.
        """
        renewed = False
        for attempt in range(1, _TRIES + 1):
            token = await self._access_token()
            try:
                response = await self._http.request(
                    method,
                    self._base + path,
                    json=json,
                    params=params,
                    headers={
                        "Authorization": f"Zoho-oauthtoken {token}",
                        "Environment": self._environment,
                        **(headers or {}),
                    },
                )
            except httpx.ConnectError:
                turned_away, reason = True, "no connection"
            except httpx.TransportError as exc:
                turned_away, reason = False, type(exc).__name__
            else:
                if response.is_success:
                    return _json(response).get("data")
                code, message = _error(response)
                if response.status_code == 401 and not renewed:
                    # The token was withdrawn early. Get another one, once.
                    renewed, self._token_ends = True, 0.0
                    continue
                if code == "DUPLICATE_VALUE" or message.startswith("Duplicate value"):
                    raise NotUnique
                if code == "FREE_USAGE_LIMIT_REACHED":
                    # Waiting a moment does not help: the owner has to act.
                    log.error("catalyst_allowance_used_up", path=path)
                    raise Unavailable("Zoho's free monthly allowance is used up.")
                turned_away = response.status_code == 429 or code in _BUSY
                if not turned_away and response.status_code < 500:
                    raise CatalystError(response.status_code, code, message)
                reason = f"{response.status_code} {code}"

            # The address and reason hold no member details, but a message might.
            log.warning(
                "catalyst_call_failed", path=path, reason=reason, attempt=attempt
            )
            if not (turned_away or repeatable):
                break
            if attempt < _TRIES:
                await asyncio.sleep(_FIRST_WAIT * 2 ** (attempt - 1))
        raise Unavailable("Catalyst did not answer.")

    async def _access_token(self) -> str:
        async with self._token_lock:
            if time.monotonic() >= self._token_ends:
                try:
                    response = await self._http.post(TOKEN_URL, data=self._sign_in)
                except httpx.TransportError as exc:
                    raise Unavailable("Zoho sign-in did not answer.") from exc
                body = _json(response)
                if "access_token" not in body:
                    # Zoho answers 200 with an error code when a key is wrong.
                    reason = str(body.get("error", response.status_code))
                    log.error("catalyst_sign_in_refused", reason=reason)
                    raise Unavailable(f"Zoho refused the sign-in: {reason}")
                self._token = body["access_token"]
                # Renewed a minute early, so it cannot end during a call.
                self._token_ends = (
                    time.monotonic() + int(body.get("expires_in", 3600)) - 60
                )
            return self._token


class RememberedReads:
    """
    A connection for one unit of work that asks each question only once.

    Every change makes it forget all answers, so a unit of work always sees what
    it has saved itself.
    """

    def __init__(self, client: Catalyst) -> None:
        self._client = client
        self._answers: dict[str, list[dict[str, Any]]] = {}

    async def query(self, zcql: str) -> list[dict[str, Any]]:
        answers = self._answers
        if zcql not in answers:
            # If a change is made meanwhile, this goes to the forgotten answers.
            answers[zcql] = await self._client.query(zcql)
        return answers[zcql]

    async def call(self, method: str, path: str, **options: Any) -> Any:
        self._answers = {}
        try:
            return await self._client.call(method, path, **options)
        finally:
            self._answers = {}


def _json(response: httpx.Response) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def _error(response: httpx.Response) -> tuple[str, str]:
    data = _json(response).get("data")
    if not isinstance(data, dict):
        return "", ""
    return str(data.get("error_code", "")), str(data.get("message", ""))


@lru_cache  # one per worker process, so its token and connections are shared
def get_client() -> CatalystClient:
    s = get_settings()
    return CatalystClient(
        client_id=s.ZOHO_CLIENT_ID,
        client_secret=s.ZOHO_CLIENT_SECRET,
        refresh_token=s.ZOHO_REFRESH_TOKEN,
        project_id=s.CATALYST_PROJECT_ID,
        environment=s.CATALYST_ENVIRONMENT,
    )


async def close_client() -> None:
    """Close the shared connection. The next `get_client` opens a new one."""
    await get_client().close()
    get_client.cache_clear()
