"""
services/matching.py – Who fits what a member is looking for.

Everything is worked out from what each profile shows to this member. A hidden
detail never decides whether, or where, someone is listed, so it cannot be
guessed by changing the filters.
"""

import uuid
from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import date, datetime

from app.models.partner_preference import PartnerPreference
from app.models.profile import Gender, Profile
from app.models.saved_profile import SavedProfile
from app.models.shortlist import Shortlist, ShortlistStatus
from app.models.user import User
from app.schemas.match import (
    ChoiceFit,
    MatchFilters,
    MatchInterest,
    MatchRead,
    WiderAges,
)
from app.schemas.profile import ProfileRead
from app.services.clock import INDIA, as_utc, month_of
from app.services.profile_access import is_caste_locked, read_as
from app.stores import Scope, UnitOfWork

OPPOSITE = {Gender.MALE: Gender.FEMALE, Gender.FEMALE: Gender.MALE}
WIDER_BY = 2  # years, at each end


# ── Does someone fit? ─────────────────────────────────────────────────────────


def _age(born: date, today: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def _age_of(profile: ProfileRead) -> int | None:
    if profile.date_of_birth is None:
        return None
    return _age(profile.date_of_birth, datetime.now(INDIA).date())


def _between(value: int | None, least: int | None, most: int | None) -> bool | None:
    if value is None:
        return None
    return (least is None or value >= least) and (most is None or value <= most)


def _one_of(value: str | None, wanted: Collection[str]) -> bool | None:
    if not value:
        return None
    return value.casefold() in {w.casefold() for w in wanted}


def _in_places(places: list[str | None], wanted: Collection[str]) -> bool | None:
    """Families type places in their own way, such as "Chennai, Tamil Nadu"."""
    known = [place.casefold() for place in places if place]
    if not known:
        return None
    return any(w.strip().casefold() in place for w in wanted for place in known)


def _lives_in(profile: ProfileRead) -> list[str | None]:
    return [profile.city, profile.state, profile.current_location]


def fit_of(profile: ProfileRead, wishes: PartnerPreference | None) -> list[ChoiceFit]:
    """Compare a profile with each choice that the member has made."""
    if wishes is None:
        return []
    w, p = wishes, profile
    ranges = (
        ("age", _age_of(p), w.age_min, w.age_max),
        ("height", p.height_cm, w.height_min_cm, w.height_max_cm),
        ("weight", p.weight_kg, w.weight_min_kg, w.weight_max_kg),
    )
    lists = (
        ("marital", p.marital_status, w.marital_statuses),
        ("education", p.qualification, w.qualifications),
        ("income", p.income_range, w.income_ranges),
        ("community", p.caste, w.castes),
        ("religion", p.religion, w.religions),
        ("dhosam", p.dhosam, w.dhosam),
        ("rashi", p.rashi, w.rashi),
        ("star", p.star, w.star),
    )
    places = (
        ("lives_in", _lives_in(p), w.current_locations),
        ("native_place", [p.native_place], w.native_locations),
    )
    found = {
        **{
            name: _between(value, least, most)
            for name, value, least, most in ranges
            if least is not None or most is not None
        },
        **{name: _one_of(value, wanted) for name, value, wanted in lists if wanted},
        **{name: _in_places(value, wanted) for name, value, wanted in places if wanted},
    }
    return [ChoiceFit(choice=name, fits=fits) for name, fits in found.items()]


def passes(profile: ProfileRead, filters: MatchFilters, own: Profile | None) -> bool:
    f, p = filters, profile
    tests: list[tuple[bool, Callable[[], bool | None]]] = [
        (
            f.age_min is not None or f.age_max is not None,
            lambda: _between(_age_of(p), f.age_min, f.age_max),
        ),
        (
            f.height_min is not None or f.height_max is not None,
            lambda: _between(p.height_cm, f.height_min, f.height_max),
        ),
        (bool(f.marital), lambda: _one_of(p.marital_status, f.marital)),
        (bool(f.education), lambda: _one_of(p.qualification, f.education)),
        (bool(f.lives_in), lambda: _in_places(_lives_in(p), f.lives_in)),
        (bool(f.dhosam), lambda: _one_of(p.dhosam, f.dhosam)),
        (
            f.same_community,
            lambda: bool(own and own.caste) and _one_of(p.caste, [own.caste]),
        ),
        (f.with_photo, lambda: bool(p.photo_keys)),
        (f.with_horoscope, lambda: p.horoscope_key is not None),
        (
            f.joined_this_month,
            lambda: as_utc(p.created_at) >= month_of(datetime.now(INDIA))[0],
        ),
        (
            bool(f.search),
            lambda: f.search.strip().casefold() in (p.full_name or "").casefold(),
        ),
    ]
    return all(test() for asked, test in tests if asked)


def wider_ages(
    everyone: Collection[MatchRead], filters: MatchFilters, own: Profile | None
) -> WiderAges | None:
    """Say how many more a slightly wider age range would find, if any."""
    if filters.age_min is None and filters.age_max is None:
        return None
    least = filters.age_min and max(18, filters.age_min - WIDER_BY)
    most = filters.age_max and min(80, filters.age_max + WIDER_BY)
    wider = filters.model_copy(update={"age_min": least, "age_max": most})
    more = sum(passes(match.profile, wider, own) for match in everyone)
    return WiderAges(age_min=least, age_max=most, more=more) if more else None


# ── Everyone whom a member can find ───────────────────────────────────────────


def _between_two(
    sent: Shortlist | None, received: Shortlist | None
) -> MatchInterest | None:
    """Of two interests that crossed, the one that matters now."""
    both = [(sent, True), (received, False)]
    found = [(i, mine) for i, mine in both if i is not None]
    if not found:
        return None

    def weight(pair: tuple[Shortlist, bool]) -> tuple[bool, bool, bool]:
        interest, mine = pair
        waits = interest.status == ShortlistStatus.SHORTLISTED
        # Accepted, then waiting for this member's answer, then for the other's.
        return interest.status == ShortlistStatus.ACCEPTED, waits and not mine, waits

    interest, mine = max(found, key=weight)
    return MatchInterest(
        id=interest.id,
        sent=mine,
        status=interest.status,
        note=interest.note,
        created_at=interest.created_at,
    )


@dataclass
class Search:
    """Everyone whom a member can find, newest first."""

    own: Profile | None
    matches: list[MatchRead]
    saved_at: dict[uuid.UUID, datetime]
    community_missing: bool = False


async def _saved(uow: UnitOfWork, own: Profile) -> list[SavedProfile]:
    return await uow.saved(Scope.centre(own.tenant_id)).list_of(own)


async def look_around(uow: UnitOfWork, member: User, own: Profile | None) -> Search:
    if own is None:
        return Search(own=None, matches=[], saved_at={})
    centre = Scope.centre(own.tenant_id)
    community = None
    if await is_caste_locked(uow, member):
        community = own.caste
        if not community:
            return Search(own=own, matches=[], saved_at={}, community_missing=True)

    profiles = await uow.profiles(centre).list_open(
        member, gender=OPPOSITE.get(own.gender), caste=community
    )
    wishes = await uow.profiles(centre).get_preference(own)
    interests = uow.interests(centre)
    whole = {"offset": 0, "limit": 100_000}
    sent = {
        i.to_profile_id: i
        for i in await interests.list_plain(sender_id=own.id, **whole)
    }
    received = {
        i.from_profile_id: i
        for i in await interests.list_plain(recipient_id=own.id, **whole)
    }
    saved_at = {s.saved_profile_id: s.created_at for s in await _saved(uow, own)}
    accepted = {
        other
        for side in (sent, received)
        for other, interest in side.items()
        if interest.status == ShortlistStatus.ACCEPTED
    }
    return Search(
        own=own,
        matches=[
            MatchRead(
                profile=read,
                photo_url=None,
                fit=fit_of(read, wishes),
                interest=_between_two(sent.get(read.id), received.get(read.id)),
                saved=read.id in saved_at,
            )
            for read in read_as(member, profiles, accepted)
        ],
        saved_at=saved_at,
    )


async def match_with(
    uow: UnitOfWork, own: Profile | None, read: ProfileRead
) -> MatchRead:
    """One profile that the member may see, as `look_around` would show it."""
    if own is None or own.id == read.id:
        return MatchRead(
            profile=read, photo_url=None, fit=[], interest=None, saved=False
        )
    centre = Scope.centre(own.tenant_id)
    wishes = await uow.profiles(centre).get_preference(own)
    interests = uow.interests(centre)
    return MatchRead(
        profile=read,
        photo_url=None,
        fit=fit_of(read, wishes),
        interest=_between_two(
            await interests.find(own.id, read.id), await interests.find(read.id, own.id)
        ),
        saved=any(s.saved_profile_id == read.id for s in await _saved(uow, own)),
    )


def best_first(matches: list[MatchRead]) -> list[MatchRead]:
    """Those that fit the most choices, and the newest among equals."""
    return sorted(matches, key=lambda m: -sum(c.fits is True for c in m.fit))
