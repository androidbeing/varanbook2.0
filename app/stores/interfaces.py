"""
stores/interfaces.py – What the server may ask of its database.

Each database has its own version of these classes. To keep that possible:
  - operations are named after their purpose and never take free-form queries,
  - they return everything the caller needs, as nothing is loaded later,
  - reads outside the scope find nothing, and writes outside it raise OutsideScope.
"""

import uuid
from collections.abc import Collection
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from decimal import Decimal
from typing import Any, Protocol

from app.models.audit_log import AuditLog
from app.models.membership_plan import (
    MembershipPlanTemplate,
    MemberSubscription,
    SubscriptionStatus,
)
from app.models.notification import Announcement
from app.models.partner_preference import PartnerPreference
from app.models.password_reset import PasswordResetToken
from app.models.payment import PaymentClaim
from app.models.profile import Gender, Profile, ProfileStatus
from app.models.refresh_token import RefreshToken
from app.models.safety import MemberBlock, MemberReport, UserDevice
from app.models.saved_profile import SavedProfile
from app.models.shortlist import Shortlist
from app.models.staff_note import StaffNote
from app.models.tenant import Tenant
from app.models.user import User, UserRole
from app.stores.base import Scope


class CentreStore(Protocol):
    """Centres (tenants), with their communities and settings."""

    async def get(self, centre_id: uuid.UUID) -> Tenant | None:
        """Return the centre, active or not."""
        ...

    async def find_active_by_slug(self, slug: str) -> Tenant | None:
        """Return the active centre with exactly this slug. Needs all centres."""
        ...

    async def list_page(
        self, *, is_active: bool | None, page: int, page_size: int
    ) -> tuple[list[Tenant], int]:
        """Return one page, counted from 1, and the total. Needs all centres."""
        ...

    async def count_active_members(
        self, centre_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, int]:
        """Return the counts by centre. Centres with no members are left out."""
        ...

    async def create(self, **fields: Any) -> Tenant:
        """Needs all centres. Raises NotUnique if the slug is in use."""
        ...

    async def update(self, centre: Tenant, **changes: Any) -> Tenant:
        """Save the changes and return the centre as stored."""
        ...


class AccountStore(Protocol):
    """
    People who sign in: members, centre staff and the platform admin.

    Also their sessions and password resets. These hold a hash of the secret,
    never the secret itself, and need all centres, as signing in comes before
    the centre is known.
    """

    async def get(self, account_id: uuid.UUID) -> User | None:
        """Return the account, active or not."""
        ...

    async def find_by_email(self, email: str) -> User | None:
        """Return the account, active or not. Needs all centres."""
        ...

    async def find_by_phone(self, phone: str) -> User | None:
        """
        Return the account that signs in with exactly this number, active or not.
        Needs all centres.
        """
        ...

    async def find_active_by_any_phone(self, numbers: Collection[str]) -> User | None:
        """
        Return the active account for any of the numbers. Needs all centres.

        The number an account signs in with wins over one typed as a contact
        number on somebody's profile. Then the oldest account wins.
        """
        ...

    async def is_phone_in_use(self, numbers: Collection[str]) -> bool:
        """Look at sign-in numbers and profiles. Needs all centres."""
        ...

    async def contacts_in_use(
        self, emails: Collection[str], numbers: Collection[str]
    ) -> set[str]:
        """
        Return those that an account has, for many people at once.

        Looks where `find_by_email` and `is_phone_in_use` do. Needs all centres.
        """
        ...

    async def list_members(
        self, *, is_active: bool | None, page: int, page_size: int
    ) -> tuple[list[User], int]:
        """
        Return one page by name, counted from 1, and the total.

        Members who asked for deletion are left out.
        """
        ...

    async def get_names(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, str]:
        """Return names by account. Unknown accounts are left out."""
        ...

    async def list_active(
        self, centre_id: uuid.UUID | None, *, role: UserRole | None = None
    ) -> list[User]:
        """
        Return every active account of a centre, or only those with this role.

        None means the platform's own accounts, which needs all centres.
        """
        ...

    async def list_staff(self, centre_ids: Collection[uuid.UUID]) -> list[User]:
        """Return the staff of these centres, also those turned off, oldest first."""
        ...

    async def create(self, **fields: Any) -> User:
        """Raises NotUnique if the email or phone is in use."""
        ...

    async def create_member(self, *, profile: dict[str, Any], **fields: Any) -> User:
        """
        Create an account together with its profile.

        If the server stops midway, the email and phone stay free, so the member
        can register again. Raises NotUnique if the email or phone is in use.
        """
        ...

    async def update(self, account: User, **changes: Any) -> User:
        """
        Save the changes and return the account as stored.

        Raises NotUnique if the email or phone is in use.
        """
        ...

    async def delete(self, account: User) -> None:
        """Remove the account with its profile, interests and everything else."""
        ...

    async def is_avatar_of_another(self, key: str, account_id: uuid.UUID) -> bool:
        """Whether someone else has this picture. Needs all centres."""
        ...

    # ── Sessions ──────────────────────────────────────────────────────────────
    async def add_session(self, **fields: Any) -> None: ...

    async def find_session(self, token_hash: str) -> RefreshToken | None:
        """Return the session, ended or not."""
        ...

    async def end_session(self, session: RefreshToken, **changes: Any) -> None:
        """Mark it as ended, and save any other changes with that."""
        ...

    async def end_all_sessions(self, account_id: uuid.UUID) -> None: ...

    # ── Password resets ───────────────────────────────────────────────────────
    async def add_password_reset(self, **fields: Any) -> None: ...

    async def find_unused_password_reset(
        self, token_hash: str
    ) -> PasswordResetToken | None:
        """Return the reset, which may have expired."""
        ...

    async def use_password_reset(self, reset: PasswordResetToken) -> None: ...

    # ── Deletion ──────────────────────────────────────────────────────────────
    async def delete_sign_ins(self, account_id: uuid.UUID) -> None:
        """Remove every session and password reset of the account."""
        ...

    async def list_awaiting_erasure(self, requested_before: datetime) -> list[User]:
        """
        Return accounts whose deletion was requested before this, not yet erased.
        Needs all centres.
        """
        ...


class ProfileStore(Protocol):
    """Biodata profiles, with their partner preferences."""

    # Every profile is returned with its account in `profile.user`.

    async def get(self, profile_id: uuid.UUID) -> Profile | None: ...

    async def find_by_account(self, account_id: uuid.UUID) -> Profile | None: ...

    async def find_by_file(self, key: str) -> Profile | None:
        """Return the profile that has this photo or horoscope."""
        ...

    async def browse(
        self,
        viewer: User,
        *,
        page: int,
        page_size: int,
        gender: str | None = None,
        status: str | None = None,
        caste: str | None = None,
        dhosam: str | None = None,
        city: str | None = None,
        search: str | None = None,
        oldest_first: bool = False,
        without_accounts: Collection[uuid.UUID] = (),
    ) -> tuple[list[Profile], int]:
        """
        Return one page, newest first and counted from 1, and the total.

        Only profiles that the viewer can reach are included, and never a
        member's own. `city` and `search`, which looks at the name, match a part
        of the text in capital or small letters. For staff, `search` also looks at
        the mobile number. Needs one centre.
        """
        ...

    async def list_open(
        self, viewer: User, *, gender: Gender | None, caste: str | None
    ) -> list[Profile]:
        """
        Return every active profile that this member can reach, the newest first.

        Never the member's own. Needs one centre.
        """
        ...

    async def ids_by_account(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, uuid.UUID]:
        """Return each account's profile. Accounts without one are left out."""
        ...

    async def count_by_status(self) -> dict[ProfileStatus, int]:
        """Return how many profiles one centre has in each state, if any."""
        ...

    async def count_since(self, moment: datetime) -> int:
        """Return how many profiles were made in one centre since then."""
        ...

    async def find_alike(self, profile: Profile) -> list[Profile]:
        """
        Return others in the centre who may be the same person, oldest first.

        They have the same date of birth, gender and first name.
        """
        ...

    async def is_reachable(self, profile: Profile, viewer: User) -> bool:
        """
        Whether the account is open, the centre has approved the person, and
        neither member has blocked the other.

        Staff also reach closed accounts, until the member asks for deletion, and
        people whom they have not approved.
        """
        ...

    async def list_unapproved(self) -> set[uuid.UUID]:
        """
        Return the accounts in one centre that wait for approval or were declined.
        """
        ...

    async def create(self, account: User, **fields: Any) -> Profile:
        """Raises NotUnique if the account already has a profile."""
        ...

    async def update(self, profile: Profile, **changes: Any) -> Profile: ...

    async def update_if(
        self, profile: Profile, expected: ProfileStatus, **changes: Any
    ) -> Profile | None:
        """
        Make the changes only if the saved status still is `expected`.

        Returns None otherwise, so the first of two decisions stands.
        """
        ...

    async def delete(self, profile: Profile) -> None:
        """Remove the profile with its preference and interests."""
        ...

    async def get_preference(self, profile: Profile) -> PartnerPreference | None: ...

    async def save_preference(
        self, profile: Profile, **fields: Any
    ) -> PartnerPreference:
        """Create or change the profile's partner preference."""
        ...


class InterestStore(Protocol):
    """Interests (shortlists) that members send each other."""

    async def get(self, interest_id: uuid.UUID) -> Shortlist | None: ...

    async def find(
        self, sender_id: uuid.UUID, recipient_id: uuid.UUID
    ) -> Shortlist | None:
        """Return the interest that one profile sent to the other."""
        ...

    async def count_sent_since(self, profile_id: uuid.UUID, moment: datetime) -> int:
        """Withdrawn interests are not counted."""
        ...

    async def list_plain(
        self,
        *,
        sender_id: uuid.UUID | None = None,
        recipient_id: uuid.UUID | None = None,
        offset: int,
        limit: int,
    ) -> list[Shortlist]:
        """Return interests without profiles, oldest first. Name one side."""
        ...

    async def page_sent(
        self,
        viewer: User,
        profile_id: uuid.UUID,
        *,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Shortlist], int]:
        """
        Return one page, newest first and counted from 1, and the total.

        Each has its recipient in `to_profile`. Recipients whom the viewer cannot
        reach are left out.
        """
        ...

    async def page_received(
        self,
        viewer: User,
        profile_id: uuid.UUID,
        *,
        status: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Shortlist], int]:
        """Like page_sent, with each sender in `from_profile`."""
        ...

    async def page_recipients(
        self, viewer: User, profile_id: uuid.UUID, *, page: int, page_size: int
    ) -> tuple[list[Profile], int]:
        """Return the reachable recipients, the newest profile first, and the total."""
        ...

    async def page_pairs(
        self, *, status: str | None, page: int, page_size: int
    ) -> tuple[list[Shortlist], int]:
        """
        Return every interest in one centre, newest first, and the total.

        Both profiles are present, reachable or not.
        """
        ...

    async def page_stage(
        self, status: str, stage: str | None, *, page: int, page_size: int
    ) -> tuple[list[Shortlist], int]:
        """
        The centre's pairs with this status and this PairStage, or without one,
        with both profiles loaded. The oldest come first. Also return the total.
        """
        ...

    async def create(self, **fields: Any) -> Shortlist:
        """Raises NotUnique if this interest was already sent."""
        ...

    async def update(self, interest: Shortlist, **changes: Any) -> Shortlist: ...

    async def delete(self, interest: Shortlist) -> None: ...

    async def accepted_among(
        self, profile_id: uuid.UUID, others: Collection[uuid.UUID]
    ) -> set[uuid.UUID]:
        """Return which of the others share an accepted interest with the profile."""
        ...


class PlanStore(Protocol):
    """
    Membership plans, their prices in each centre, and who has joined them.

    The plans themselves belong to the platform, so every scope can read them and
    changing them needs all centres. Memberships have their plan in
    `plan_template`.
    """

    async def list_plans(
        self, *, include_inactive: bool = False
    ) -> list[MembershipPlanTemplate]:
        """Return the plans in the order in which they are shown."""
        ...

    async def get_plan(self, plan_id: uuid.UUID) -> MembershipPlanTemplate | None:
        """Return the plan, active or not."""
        ...

    async def find_plan_lasting(self, months: int) -> MembershipPlanTemplate | None:
        """Return the plan of this length, active or not."""
        ...

    async def create_plan(self, **fields: Any) -> MembershipPlanTemplate:
        """Raises NotUnique if the name is in use."""
        ...

    async def update_plan(
        self, plan: MembershipPlanTemplate, **changes: Any
    ) -> MembershipPlanTemplate:
        """Raises NotUnique if the name is in use."""
        ...

    # ── A centre's own prices ─────────────────────────────────────────────────
    async def list_prices(self) -> dict[uuid.UUID, Decimal]:
        """Return one centre's own active prices by plan."""
        ...

    async def save_price(
        self, plan: MembershipPlanTemplate, *, price: Decimal, is_active: bool
    ) -> None:
        """Set one centre's own price for a plan."""
        ...

    # ── Memberships ───────────────────────────────────────────────────────────
    async def find_active_membership(self, account: User) -> MemberSubscription | None:
        """A member has at most one in a centre."""
        ...

    async def get_membership(
        self, membership_id: uuid.UUID
    ) -> MemberSubscription | None: ...

    async def page_memberships(
        self,
        *,
        page: int,
        page_size: int,
        statuses: Collection[SubscriptionStatus] = (),
        account_id: uuid.UUID | None = None,
        search: str | None = None,
    ) -> tuple[list[MemberSubscription], int]:
        """
        Return one centre's memberships, newest first, and the total.

        Without `statuses`, those in any state are returned.
        `search` is part of the member's name or email, in any letter case.
        """
        ...

    async def create_membership(self, **fields: Any) -> MemberSubscription:
        """Raises NotUnique if the member already has an active one."""
        ...

    async def update_membership(
        self, membership: MemberSubscription, **changes: Any
    ) -> MemberSubscription: ...

    async def clear_notes(self, account_id: uuid.UUID) -> bool:
        """Empty the notes on the member's memberships. Return whether any exist."""
        ...

    async def latest_memberships(
        self, account_ids: Collection[uuid.UUID]
    ) -> dict[uuid.UUID, MemberSubscription]:
        """Return each member's active membership, or the last one to end."""
        ...

    async def list_members_with_plan(self) -> set[uuid.UUID]:
        """Return the accounts in one centre that have an active membership."""
        ...

    async def count_ending(self, start: datetime, end: datetime) -> int:
        """Return how many active memberships of one centre end in this time."""
        ...

    async def list_ending(
        self, start: datetime, end: datetime, *, page: int, page_size: int
    ) -> list[MemberSubscription]:
        """Return a page of those that count_ending counts, the first to end first."""
        ...

    async def end_overdue(self, now: datetime) -> list[tuple[MemberSubscription, User]]:
        """
        End the active memberships whose time is over. Needs all centres.

        Return those that this call ended, each with its member.
        """
        ...

    async def mark_ending_soon(
        self, now: datetime, until: datetime
    ) -> list[tuple[MemberSubscription, User]]:
        """
        Mark active memberships that end in this time as warned. Needs all centres.

        Return those that this call marked, each with its member.
        """
        ...


class PaymentStore(Protocol):
    """What members say they have paid, until the staff check it."""

    async def add(self, member: User, **fields: Any) -> PaymentClaim:
        """Raises NotUnique if one of the member's still waits."""
        ...

    async def get(self, claim_id: uuid.UUID) -> PaymentClaim | None: ...

    async def list_of(self, account_id: uuid.UUID) -> list[PaymentClaim]:
        """Return all of the member's, the newest first."""
        ...

    async def page_waiting(
        self, *, page: int, page_size: int
    ) -> tuple[list[PaymentClaim], int]:
        """Return one page of one centre's, the oldest first, and the total."""
        ...

    async def list_like(self, claim: PaymentClaim) -> list[PaymentClaim]:
        """Return the centre's others with the same reference, the oldest first."""
        ...

    async def is_proof(self, key: str) -> bool:
        """Whether a claim has this file as its proof."""
        ...

    async def decide(self, claim: PaymentClaim, **changes: Any) -> PaymentClaim | None:
        """
        Make the changes only if the claim still waits.

        Returns None otherwise, so the first of two decisions stands.
        """
        ...

    async def remove_all_of(self, account_id: uuid.UUID) -> None: ...


class SafetyStore(Protocol):
    """Members blocking and reporting each other."""

    async def find_block(
        self, blocker_id: uuid.UUID, blocked_id: uuid.UUID
    ) -> MemberBlock | None:
        """Return the block in this direction only."""
        ...

    async def add_block(self, blocker: User, blocked: User) -> MemberBlock:
        """Raises NotUnique if it already exists."""
        ...

    async def remove_block(self, blocker_id: uuid.UUID, blocked_id: uuid.UUID) -> None:
        """Do nothing if there is no such block."""
        ...

    async def remove_blocks_with(self, account_id: uuid.UUID) -> None:
        """Remove every block by or of this member."""
        ...

    async def list_blocks(
        self, blocker_id: uuid.UUID
    ) -> list[tuple[MemberBlock, Profile]]:
        """
        Return the member's blocks, newest first, with whom they blocked.

        Members who asked for deletion are left out.
        """
        ...

    async def add_report(self, **fields: Any) -> MemberReport: ...

    async def get_report(self, report_id: uuid.UUID) -> MemberReport | None: ...

    async def page_reports(
        self,
        *,
        page: int,
        page_size: int,
        status: str | None = None,
        created_before: datetime | None = None,
        oldest_first: bool = False,
    ) -> tuple[list[MemberReport], int]:
        """Return one page, newest first unless asked otherwise, and the total."""
        ...

    async def update_report(
        self, report: MemberReport, **changes: Any
    ) -> MemberReport: ...


class DeviceStore(Protocol):
    """
    Phones and browsers that receive notifications. Needs all centres.

    `User.fcm_token` is the older place for one such token, and is kept in step.
    """

    async def register(
        self, account_id: uuid.UUID, token: str, **details: Any
    ) -> UserDevice:
        """Give the device to this account alone, whoever had it before."""
        ...

    async def forget(self, account_id: uuid.UUID, token: str) -> None:
        """Do nothing if the device is not this account's."""
        ...

    async def forget_all(self, account_id: uuid.UUID) -> None: ...

    async def list_for(self, account_ids: Collection[uuid.UUID]) -> list[UserDevice]:
        """Return the registered devices, without older tokens."""
        ...


class StaffNoteStore(Protocol):
    """What one centre's staff write about its members."""

    async def add(
        self, profile: Profile, *, author_id: uuid.UUID, body: str
    ) -> StaffNote: ...

    async def get(self, note_id: uuid.UUID) -> StaffNote | None: ...

    async def list_about(self, profile: Profile) -> list[StaffNote]:
        """Newest first."""
        ...

    async def delete(self, note: StaffNote) -> None: ...


class AnnouncementStore(Protocol):
    """One centre's messages to all its members."""

    async def add(self, **fields: Any) -> Announcement: ...

    async def get(self, announcement_id: uuid.UUID) -> Announcement | None: ...

    async def list_page(
        self, *, page: int, page_size: int
    ) -> tuple[list[Announcement], int]:
        """Return one page, newest first and counted from 1, and the total."""
        ...

    async def delete(self, announcement: Announcement) -> None: ...


class SavedStore(Protocol):
    """Profiles that members of one centre keep for later."""

    async def add(self, owner: Profile, other: Profile) -> SavedProfile:
        """Raises NotUnique if it is on the list already."""
        ...

    async def list_of(self, owner: Profile) -> list[SavedProfile]:
        """Return the member's whole list, the newest first."""
        ...

    async def remove(self, owner: Profile, other_id: uuid.UUID) -> None:
        """Harmless if it is not on the list."""
        ...


class ActivityStore(Protocol):
    """The log of changes. It can only grow."""

    async def add(self, **fields: Any) -> None: ...

    async def page(
        self,
        actions: Collection[str],
        *,
        since: datetime,
        page: int,
        page_size: int,
        centre_id: uuid.UUID | None = None,
    ) -> tuple[list[AuditLog], int]:
        """Return these actions and their total, the newest first. For all centres."""
        ...


class UnitOfWork(Protocol):
    """
    One request's or job's use of the database.

    Its changes are saved together when the work ends, or undone if it fails.
    """

    def centres(self, scope: Scope) -> CentreStore: ...

    def accounts(self, scope: Scope) -> AccountStore: ...

    def profiles(self, scope: Scope) -> ProfileStore: ...

    def interests(self, scope: Scope) -> InterestStore: ...

    def plans(self, scope: Scope) -> PlanStore: ...

    def payments(self, scope: Scope) -> PaymentStore: ...

    def safety(self, scope: Scope) -> SafetyStore: ...

    def devices(self, scope: Scope) -> DeviceStore: ...

    def announcements(self, scope: Scope) -> AnnouncementStore: ...

    def staff_notes(self, scope: Scope) -> StaffNoteStore: ...

    def saved(self, scope: Scope) -> SavedStore: ...

    def activity(self, scope: Scope) -> ActivityStore: ...

    def savepoint(self) -> AbstractAsyncContextManager[None]:
        """
        Undo only the changes made inside `async with`, if it fails.

        Records changed inside must be read again after a failure.
        """
        ...
