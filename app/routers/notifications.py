"""
routers/notifications.py – Messages from a centre to its members' phones, and
which kinds of alert a person wants.
"""

import uuid
from typing import Annotated

import structlog
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Query,
    status,
)

from app.auth.dependencies import get_current_user, require_admin
from app.models.notification import KINDS_BY_ROLE, AlertKind
from app.models.user import User
from app.schemas.notification import (
    AnnouncementCreate,
    AnnouncementList,
    AnnouncementRead,
)
from app.schemas.profile import NotificationEnqueue
from app.services.notification import deliver, is_set_up, prepare_announcement
from app.services.profile_access import assert_approved
from app.stores import Scope, UnitOfWork, get_uow

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/notifications", tags=["Push Notifications"])


def _assert_set_up() -> None:
    if not is_set_up():
        raise HTTPException(
            status_code=503, detail="Messages to phones are not set up yet."
        )


@router.post(
    "/enqueue",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Send a message to one person's devices",
)
async def enqueue_notification(
    payload: NotificationEnqueue,
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> dict:
    """
    Sent after the answer. Staff can only reach people of their own centre, and
    not those who switched off messages from it.
    """
    target = await uow.accounts(Scope.all_centres()).get(payload.user_id)
    if not target:
        raise HTTPException(status_code=404, detail="Target user not found.")
    if target.tenant_id != current_user.tenant_id:
        raise HTTPException(
            status_code=403,
            detail="Cannot send notifications to users in other tenants.",
        )
    _assert_set_up()

    messages = await prepare_announcement(
        uow, [target], payload.title, payload.body, payload.data
    )
    if not messages:
        raise HTTPException(
            status_code=422,
            detail=(
                "This person has not signed in on a phone, or has switched off "
                "messages from the centre."
            ),
        )
    background.add_task(deliver, messages)
    return {"status": "queued", "target_user_id": str(payload.user_id)}


@router.post(
    "/broadcast",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Send a message to everyone in the centre, without keeping it",
    deprecated=True,
)
async def broadcast_notification(
    title: str,
    body: str,
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> dict:
    """Sent after the answer, to every device of each active person who wants it."""
    _assert_set_up()
    if current_user.tenant_id:
        recipients = await _audience(uow, current_user.tenant_id)
    else:  # the platform admin reaches the platform's own accounts
        recipients = await uow.accounts(Scope.all_centres()).list_active(None)
    messages = await prepare_announcement(uow, recipients, title, body)
    if not messages:
        return {"status": "no_recipients", "count": 0}
    background.add_task(deliver, messages)
    return {
        "status": "queued",
        "recipient_count": len({message.user_id for message in messages}),
    }


# ── Announcements ─────────────────────────────────────────────────────────────
def _own_centre(user: User) -> uuid.UUID:
    if not user.tenant_id:
        raise HTTPException(status_code=403, detail="Announcements belong to a centre.")
    return user.tenant_id


async def _audience(uow: UnitOfWork, centre_id: uuid.UUID) -> list[User]:
    """Everyone active, except people whom the centre has not approved."""
    centre = Scope.centre(centre_id)
    strangers = await uow.profiles(centre).list_unapproved()
    people = await uow.accounts(centre).list_active(centre_id)
    return [person for person in people if person.id not in strangers]


@router.post(
    "/announcements",
    response_model=AnnouncementRead,
    status_code=status.HTTP_201_CREATED,
    summary="Tell everyone in the centre something",
)
async def add_announcement(
    payload: AnnouncementCreate,
    background: BackgroundTasks,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> AnnouncementRead:
    """Kept for reading in the app, and sent to the phones of those who want it."""
    centre_id = _own_centre(current_user)
    announcement = await uow.announcements(Scope.centre(centre_id)).add(
        author_id=current_user.id, title=payload.title, body=payload.body
    )
    if is_set_up():
        try:
            async with uow.savepoint():
                people = [
                    person
                    for person in await _audience(uow, centre_id)
                    if person.id != current_user.id
                ]
                messages = await prepare_announcement(
                    uow, people, payload.title, payload.body
                )
            background.add_task(deliver, messages)
        except Exception:
            log.exception("alert_not_prepared", type="announcement")
    return AnnouncementRead.model_validate(announcement)


@router.get(
    "/announcements",
    response_model=AnnouncementList,
    summary="My centre's announcements, newest first",
)
async def list_announcements(
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
) -> AnnouncementList:
    centre = Scope.centre(_own_centre(current_user))
    await assert_approved(uow, current_user)
    items, total = await uow.announcements(centre).list_page(page=page, page_size=size)
    return AnnouncementList(
        items=[AnnouncementRead.model_validate(item) for item in items],
        total=total,
        page=page,
        size=size,
    )


@router.delete(
    "/announcements/{announcement_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove an announcement",
)
async def delete_announcement(
    announcement_id: uuid.UUID,
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(require_admin)],
) -> None:
    """Alerts that already arrived stay on the phones."""
    announcements = uow.announcements(Scope.centre(_own_centre(current_user)))
    announcement = await announcements.get(announcement_id)
    if not announcement:
        raise HTTPException(status_code=404, detail="Announcement not found.")
    await announcements.delete(announcement)


# ── What a person wants to receive ────────────────────────────────────────────
def _choices(user: User) -> dict[AlertKind, bool]:
    muted = user.muted_alerts or []
    return {kind: kind.value not in muted for kind in KINDS_BY_ROLE[user.role]}


@router.get("/choices", summary="Which kinds of alert I receive")
async def get_choices(
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[AlertKind, bool]:
    return _choices(current_user)


@router.patch("/choices", summary="Switch kinds of alert on or off")
async def change_choices(
    payload: dict[AlertKind, bool],
    uow: Annotated[UnitOfWork, Depends(get_uow)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict[AlertKind, bool]:
    """Kinds that are left out stay as they are."""
    choices = _choices(current_user)
    if payload.keys() - choices.keys():
        raise HTTPException(
            status_code=422, detail="You do not receive this kind of alert."
        )
    choices |= payload
    muted = [kind.value for kind, wanted in choices.items() if not wanted]
    updated = await uow.accounts(Scope.all_centres()).update(
        current_user, muted_alerts=muted or None
    )
    return _choices(updated)
