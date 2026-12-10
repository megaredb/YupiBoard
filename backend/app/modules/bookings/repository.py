import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from math import ceil
from typing import Literal

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.core.repositories import BaseRepository
from app.modules.bookings.models import (
    ACTIVE_BOOKING_STATUSES,
    BLOCKED_BOOKING_STATUSES,
    SEATED_BOOKING_STATUSES,
    Booking,
    BookingStatus,
)
from app.modules.events.models import Event, EventStatus
from app.modules.reviews.models import Review
from app.modules.users.models import User

# The waitlist is a queue: players the organizer accepted come first, in the order they were
# accepted, then the rest in the order they joined.
WAITLIST_ORDER = (
    Booking.is_preapproved.desc(),
    Booking.preapproved_at.asc().nullslast(),
    Booking.created_at.asc(),
    Booking.id.asc(),
)


@dataclass(frozen=True, slots=True)
class ClosedBookingRow:
    booking_id: uuid.UUID
    event_id: uuid.UUID
    user_id: uuid.UUID
    event_title: str


class BookingRepository(BaseRepository[Booking]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Booking, session)

    async def get_active_booking(
        self, event_id: uuid.UUID, user_id: uuid.UUID
    ) -> Booking | None:
        result = await self.session.execute(
            select(Booking)
            .options(joinedload(Booking.user), joinedload(Booking.event))
            .where(
                Booking.event_id == event_id,
                Booking.user_id == user_id,
                Booking.status.in_(ACTIVE_BOOKING_STATUSES | BLOCKED_BOOKING_STATUSES),
            )
            .order_by(Booking.created_at.desc(), Booking.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_first_waitlisted(self, event_id: uuid.UUID) -> Booking | None:
        result = await self.session.execute(
            select(Booking)
            .options(joinedload(Booking.user), joinedload(Booking.event))
            .where(
                Booking.event_id == event_id,
                Booking.status == BookingStatus.WAITLIST,
            )
            .order_by(*WAITLIST_ORDER)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def create_booking(
        self,
        event_id: uuid.UUID,
        user_id: uuid.UUID,
        status: BookingStatus = BookingStatus.PENDING,
    ) -> Booking:
        return await self.create(
            event_id=event_id,
            user_id=user_id,
            status=status,
        )

    async def get_by_id_for_event(
        self, booking_id: uuid.UUID, event_id: uuid.UUID
    ) -> Booking | None:
        result = await self.session.execute(
            select(Booking)
            .options(joinedload(Booking.user), joinedload(Booking.event))
            .where(Booking.id == booking_id, Booking.event_id == event_id)
        )
        return result.scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: uuid.UUID,
        page: int,
        limit: int,
        status: BookingStatus | None = None,
        sort_by: Literal["date", "name"] = "date",
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> tuple[list[Booking], int, int]:
        latest_per_event = (
            select(Booking.id)
            .distinct(Booking.event_id)
            .where(Booking.user_id == user_id)
            .order_by(Booking.event_id, Booking.created_at.desc(), Booking.id.desc())
            .subquery()
        )
        filters = [
            Booking.user_id == user_id,
            Booking.id.in_(select(latest_per_event.c.id)),
        ]
        if status is not None:
            filters.append(Booking.status == status)
        else:
            filters.append(Booking.status != BookingStatus.CANCELLED_BY_PLAYER)
        total = int(
            await self.session.scalar(
                select(func.count()).select_from(Booking).where(*filters)
            )
            or 0
        )
        sort_column = Booking.created_at if sort_by == "date" else Event.title
        ordering = (
            sort_column.asc() if sort_order == "asc" else sort_column.desc(),
            Booking.id,
        )
        result = await self.session.execute(
            select(Booking)
            .join(Event, Event.id == Booking.event_id)
            .options(joinedload(Booking.event), joinedload(Booking.user))
            .where(*filters)
            .order_by(*ordering)
            .offset((page - 1) * limit)
            .limit(limit)
        )
        return list(result.scalars().all()), total, ceil(total / limit) if total else 1

    async def list_for_event(
        self,
        event_id: uuid.UUID,
        page: int,
        limit: int,
        status: BookingStatus | None = None,
        sort_by: Literal["date", "name"] = "date",
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> tuple[list[Booking], int, int]:
        filters = [Booking.event_id == event_id]
        if status is not None:
            filters.append(Booking.status == status)
        total = int(
            await self.session.scalar(
                select(func.count()).select_from(Booking).where(*filters)
            )
            or 0
        )
        sort_column = (
            Booking.created_at
            if sort_by == "date"
            else func.lower(func.coalesce(User.first_name, User.email))
        )
        ordering = (
            WAITLIST_ORDER
            if status == BookingStatus.WAITLIST
            else (
                sort_column.asc() if sort_order == "asc" else sort_column.desc(),
                Booking.id,
            )
        )
        result = await self.session.execute(
            select(Booking)
            .join(User, User.id == Booking.user_id)
            .options(joinedload(Booking.user), joinedload(Booking.event))
            .where(*filters)
            .order_by(*ordering)
            .offset((page - 1) * limit)
            .limit(limit)
        )
        return list(result.scalars().all()), total, ceil(total / limit) if total else 1

    async def delete_reviews_between(
        self, event_id: uuid.UUID, organizer_id: uuid.UUID, player_id: uuid.UUID
    ) -> None:
        """Removes the reviews the organizer and the player left each other for the
        event. Deleted one by one so the Review listener recomputes both ratings."""
        result = await self.session.execute(
            select(Review).where(
                Review.event_id == event_id,
                or_(
                    and_(
                        Review.reviewer_id == player_id,
                        Review.reviewee_id == organizer_id,
                    ),
                    and_(
                        Review.reviewer_id == organizer_id,
                        Review.reviewee_id == player_id,
                    ),
                ),
            )
        )
        for review in result.scalars().all():
            await self.session.delete(review)
        await self.session.flush()

    async def get_latest_for_user(
        self, event_id: uuid.UUID, user_id: uuid.UUID
    ) -> Booking | None:
        result = await self.session.execute(
            select(Booking)
            .where(Booking.event_id == event_id, Booking.user_id == user_id)
            .order_by(Booking.created_at.desc(), Booking.id.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def has_complaint_eligible_booking(
        self, event_id: uuid.UUID, user_id: uuid.UUID
    ) -> bool:
        count = await self.session.scalar(
            select(func.count())
            .select_from(Booking)
            .where(
                Booking.event_id == event_id,
                Booking.user_id == user_id,
                Booking.status != BookingStatus.REJECTED,
            )
        )
        return bool(count)

    async def has_started_booking_in_attendance_window(
        self, user_id: uuid.UUID, now: datetime
    ) -> bool:
        from app.modules.events.models import REVIEW_WINDOW

        cutoff = now - REVIEW_WINDOW
        count = await self.session.scalar(
            select(func.count(Booking.id))
            .select_from(Booking)
            .join(Event, Event.id == Booking.event_id)
            .where(
                Booking.user_id == user_id,
                Booking.status.in_(
                    (
                        BookingStatus.CONFIRMED,
                        BookingStatus.ATTENDED,
                        BookingStatus.NO_SHOW,
                    )
                ),
                Event.is_deleted.is_(False),
                Event.status.in_(
                    (EventStatus.PUBLISHED, EventStatus.ONGOING, EventStatus.COMPLETED)
                ),
                Event.start_datetime <= now,
                Event.end_datetime > cutoff,
            )
        )
        return bool(count)

    async def list_active_upcoming_for_user(
        self, user_id: uuid.UUID
    ) -> Sequence[Booking]:
        result = await self.session.execute(
            select(Booking)
            .join(Event, Event.id == Booking.event_id)
            .where(
                Booking.user_id == user_id,
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
                Event.is_deleted.is_(False),
                Event.status.in_((EventStatus.PUBLISHED, EventStatus.ON_MODERATION)),
                Event.start_datetime > func.now(),
            )
            .order_by(Booking.created_at.asc())
        )
        return result.scalars().all()

    async def mark_unmarked_as_attended(
        self, ended_before: datetime
    ) -> list[ClosedBookingRow]:
        """CONFIRMED -> ATTENDED for completed events whose 48h review window expired
        without an explicit organizer mark (SRS 3.2.22.3, BR-05)."""
        result = await self.session.execute(
            update(Booking)
            .where(
                Booking.event_id == Event.id,
                Event.status == EventStatus.COMPLETED,
                Event.end_datetime <= ended_before,
                Booking.status == BookingStatus.CONFIRMED,
            )
            .values(status=BookingStatus.ATTENDED)
            .returning(Booking.id, Booking.event_id, Booking.user_id, Event.title)
            .execution_options(synchronize_session=False)
        )
        return [
            ClosedBookingRow(
                booking_id=row[0],
                event_id=row[1],
                user_id=row[2],
                event_title=row[3],
            )
            for row in result.all()
        ]

    async def close_open_requests_of_started_events(
        self, now: datetime
    ) -> list[ClosedBookingRow]:
        """PENDING/WAITLIST -> CANCELLED_BY_SYSTEM once the event has started: nobody can
        accept them any more, so they must not keep showing as waiting for a seat."""
        result = await self.session.execute(
            update(Booking)
            .where(
                Booking.event_id == Event.id,
                Event.start_datetime <= now,
                Booking.status.in_((BookingStatus.PENDING, BookingStatus.WAITLIST)),
            )
            .values(
                status=BookingStatus.CANCELLED_BY_SYSTEM,
                is_preapproved=False,
                preapproved_at=None,
            )
            .returning(Booking.id, Booking.event_id, Booking.user_id, Event.title)
            .execution_options(synchronize_session=False)
        )
        return [
            ClosedBookingRow(
                booking_id=row[0],
                event_id=row[1],
                user_id=row[2],
                event_title=row[3],
            )
            for row in result.all()
        ]

    async def get_confirmed_participants(self, event_id: uuid.UUID) -> Sequence[User]:
        result = await self.session.execute(
            select(User)
            .join(Booking, Booking.user_id == User.id)
            .where(
                Booking.event_id == event_id,
                Booking.status.in_(SEATED_BOOKING_STATUSES),
            )
            .order_by(Booking.created_at.asc())
        )
        return result.scalars().all()

    async def is_confirmed_participant(
        self, event_id: uuid.UUID, user_id: uuid.UUID
    ) -> bool:
        count = await self.session.scalar(
            select(func.count())
            .select_from(Booking)
            .where(
                Booking.event_id == event_id,
                Booking.user_id == user_id,
                Booking.status.in_(SEATED_BOOKING_STATUSES),
            )
        )
        return bool(count and count > 0)
