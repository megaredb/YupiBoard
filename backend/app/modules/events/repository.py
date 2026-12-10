import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import datetime
from math import ceil
from typing import Any, Literal, NamedTuple

from sqlalchemy import (
    Boolean,
    ColumnElement,
    Numeric,
    String,
    and_,
    case,
    cast,
    func,
    null,
    or_,
    select,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import contains_eager, joinedload, selectinload

from app.core.repositories import BaseRepository
from app.modules.events.models import REVIEW_WINDOW, Event, EventStatus
from app.modules.events.schemas import EventFilterParams, EventSortBy, SortOrder
from app.modules.users.models import User

LIKE_ESCAPE = "\\"


def _contains_pattern(value: str) -> str:
    escaped = (
        value.replace(LIKE_ESCAPE, LIKE_ESCAPE * 2)
        .replace("%", f"{LIKE_ESCAPE}%")
        .replace("_", f"{LIKE_ESCAPE}_")
    )
    return f"%{escaped}%"


class CompletedEventRow(NamedTuple):
    id: uuid.UUID
    organizer_id: uuid.UUID
    title: str
    end_datetime: datetime

    @property
    def review_deadline(self) -> datetime:
        return self.end_datetime + REVIEW_WINDOW


class EventRepository(BaseRepository[Event]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Event, session)

    async def find_catalog(
        self,
        filters: EventFilterParams,
        current_user_id: uuid.UUID | None = None,
    ) -> tuple[Sequence[tuple[Event, float | None, bool, Any]], int, int]:
        from app.modules.bookings.models import Booking
        from app.modules.favorites.models import Favorite

        distance_meters: ColumnElement[Any] | None = None
        distance_km: ColumnElement[Any] | None = None
        if filters.lat is not None and filters.lon is not None:
            distance_meters = func.earth_distance(
                func.ll_to_earth(Event.lat, Event.lon),
                func.ll_to_earth(filters.lat, filters.lon),
            )
            distance_km = cast(distance_meters / 1000.0, Numeric(10, 1))

        conditions = self._build_conditions(filters, distance_meters)
        ordering = self._build_ordering(filters, distance_km)

        count_result = await self.session.execute(
            select(func.count(Event.id))
            .select_from(Event)
            .join(Event.organizer)
            .where(*conditions)
        )
        total = count_result.scalar_one()
        total_pages = ceil(total / filters.limit) if total > 0 else 1

        distance_column = (
            distance_km if distance_km is not None else cast(null(), Numeric(10, 1))
        )
        is_favorite_col = (
            case((Favorite.user_id.is_not(None), True), else_=False)
            if current_user_id is not None
            else cast(False, Boolean)
        )
        user_booking_col = (
            select(Booking.status)
            .where(
                Booking.event_id == Event.id,
                Booking.user_id == current_user_id,
            )
            .order_by(Booking.created_at.desc(), Booking.id.desc())
            .limit(1)
            .correlate(Event)
            .scalar_subquery()
            if current_user_id is not None
            else cast(null(), String)
        )

        query = (
            select(
                Event,
                distance_column.label("distance_km"),
                is_favorite_col.label("is_favorite"),
                user_booking_col.label("user_booking_status"),
            )
            .join(Event.organizer)
            .options(contains_eager(Event.organizer))
        )
        if current_user_id is not None:
            query = query.outerjoin(
                Favorite,
                (Favorite.event_id == Event.id) & (Favorite.user_id == current_user_id),
            )

        query = (
            query.where(*conditions)
            .order_by(*ordering)
            .offset((filters.page - 1) * filters.limit)
            .limit(filters.limit)
        )
        result = await self.session.execute(query)
        rows = [
            (
                row[0],
                float(row[1]) if row[1] is not None else None,
                bool(row[2]),
                row[3] if row[3] is not None else None,
            )
            for row in result.all()
        ]
        return rows, total, total_pages

    def _build_conditions(
        self,
        filters: EventFilterParams,
        distance_meters: ColumnElement[Any] | None,
    ) -> list[ColumnElement[bool]]:
        include_history = filters.include_past and (
            filters.organizer_id is not None or filters.participant_id is not None
        )
        conditions: list[ColumnElement[bool]] = [
            Event.is_deleted.is_(False),
            Event.is_verified.is_(True),
        ]
        if include_history:
            conditions.append(
                Event.status.in_(
                    (
                        EventStatus.PUBLISHED,
                        EventStatus.ONGOING,
                        EventStatus.COMPLETED,
                    )
                )
            )
        else:
            conditions.extend(
                [
                    Event.status == EventStatus.PUBLISHED,
                    Event.start_datetime > func.now(),
                ]
            )

        if filters.title:
            conditions.append(
                Event.title.ilike(_contains_pattern(filters.title), escape=LIKE_ESCAPE)
            )

        if filters.organizer_id is not None:
            conditions.append(Event.organizer_id == filters.organizer_id)
        if filters.participant_id is not None:
            from app.modules.bookings.models import Booking, BookingStatus

            booking_match: ColumnElement[bool] = (
                or_(
                    Booking.status == BookingStatus.ATTENDED,
                    and_(
                        Booking.status == BookingStatus.CONFIRMED,
                        Event.status.in_((EventStatus.PUBLISHED, EventStatus.ONGOING)),
                    ),
                )
                if include_history
                else Booking.status.in_(
                    (BookingStatus.CONFIRMED, BookingStatus.ATTENDED)
                )
            )
            conditions.append(
                select(Booking.id)
                .where(
                    Booking.event_id == Event.id,
                    Booking.user_id == filters.participant_id,
                    booking_match,
                )
                .correlate(Event)
                .exists()
            )
        if filters.organizer_name:
            full_name = func.concat_ws(" ", User.first_name, User.last_name)
            conditions.append(
                full_name.ilike(
                    _contains_pattern(filters.organizer_name), escape=LIKE_ESCAPE
                )
            )
        if filters.organizer_rating_min is not None:
            conditions.append(User.rating_as_organizer >= filters.organizer_rating_min)
        if filters.organizer_rating_max is not None:
            conditions.append(User.rating_as_organizer <= filters.organizer_rating_max)

        if filters.city:
            conditions.append(func.lower(Event.city) == filters.city.lower())
        if distance_meters is not None and filters.radius_km is not None:
            conditions.append(distance_meters <= filters.radius_km * 1000.0)

        if filters.date_from is not None:
            conditions.append(Event.start_datetime >= filters.date_from)
        if filters.date_to is not None:
            conditions.append(Event.start_datetime <= filters.date_to)

        if filters.cost_min is not None:
            conditions.append(Event.entry_cost >= filters.cost_min)
        if filters.cost_max is not None:
            conditions.append(Event.entry_cost <= filters.cost_max)

        if filters.available_seats_min is not None:
            conditions.append(
                Event.max_players - Event.current_confirmed
                >= filters.available_seats_min
            )

        return conditions

    def _build_ordering(
        self,
        filters: EventFilterParams,
        distance_km: ColumnElement[Any] | None,
    ) -> list[Any]:
        is_promoted_order = case(
            (Event.promoted_to_datetime > func.now(), 0),
            else_=1,
        )
        if filters.sort_by is None:
            ordering: list[Any] = [
                is_promoted_order,
                *(
                    [distance_km, Event.start_datetime.asc()]
                    if distance_km is not None
                    else [Event.start_datetime.asc()]
                ),
            ]
        else:
            sort_columns: dict[EventSortBy, Any] = {
                EventSortBy.TITLE: func.lower(Event.title),
                EventSortBy.DATE: Event.start_datetime,
                EventSortBy.DISTANCE: distance_km,
                EventSortBy.COST: Event.entry_cost,
            }
            column = sort_columns[filters.sort_by]
            if column is None:
                raise ValueError("lat and lon are required to sort by distance")
            ordering = [
                is_promoted_order,
                column.desc() if filters.sort_order == SortOrder.DESC else column.asc(),
            ]
            if filters.sort_by == EventSortBy.DISTANCE:
                ordering.append(Event.start_datetime.asc())

        ordering.append(Event.id)
        return ordering

    async def get_by_id_with_organizer(self, event_id: uuid.UUID) -> Event | None:
        result = await self.session.execute(
            select(Event)
            .options(joinedload(Event.organizer))
            .where(Event.id == event_id, Event.is_deleted.is_(False))
        )
        return result.scalar_one_or_none()

    async def lock_event(self, event_id: uuid.UUID) -> Event | None:
        result = await self.session.execute(
            select(Event)
            .where(Event.id == event_id, Event.is_deleted.is_(False))
            .with_for_update()
        )
        return result.scalar_one_or_none()

    async def lock_cancellable_for_organizer(
        self, organizer_id: uuid.UUID, at: datetime
    ) -> Sequence[Event]:
        result = await self.session.execute(
            select(Event)
            .where(
                Event.organizer_id == organizer_id,
                Event.is_deleted.is_(False),
                or_(
                    Event.status == EventStatus.ON_MODERATION,
                    and_(
                        Event.status == EventStatus.PUBLISHED,
                        Event.start_datetime > at,
                    ),
                ),
            )
            .order_by(Event.start_datetime, Event.id)
            .with_for_update(skip_locked=True)
        )
        return result.scalars().all()

    async def is_event_favorite(self, event_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        from app.modules.favorites.models import Favorite

        result = await self.session.scalar(
            select(func.count(Favorite.user_id)).where(
                Favorite.event_id == event_id, Favorite.user_id == user_id
            )
        )
        return bool(result and result > 0)

    async def get_user_booking_status(
        self, event_id: uuid.UUID, user_id: uuid.UUID
    ) -> Any | None:
        from app.modules.bookings.models import Booking

        result = await self.session.scalar(
            select(Booking.status)
            .where(
                Booking.event_id == event_id,
                Booking.user_id == user_id,
            )
            .order_by(Booking.created_at.desc(), Booking.id.desc())
            .limit(1)
        )
        return result

    async def get_user_booking_rejection_reason(
        self, event_id: uuid.UUID, user_id: uuid.UUID
    ) -> str | None:
        from app.modules.bookings.models import Booking

        result = await self.session.scalar(
            select(Booking.rejection_reason)
            .where(
                Booking.event_id == event_id,
                Booking.user_id == user_id,
            )
            .order_by(Booking.created_at.desc(), Booking.id.desc())
            .limit(1)
        )
        return result

    async def find_by_organizer(
        self,
        organizer_id: uuid.UUID,
        *,
        current_user_id: uuid.UUID | None = None,
        status: EventStatus | None = None,
        page: int = 1,
        limit: int = 20,
        sort_by: Literal["date", "name"] = "date",
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> tuple[Sequence[tuple[Event, bool]], int, int]:
        from app.modules.favorites.models import Favorite

        filters = [Event.organizer_id == organizer_id, Event.is_deleted.is_(False)]
        if status is not None:
            filters.append(Event.status == status)
        count = await self.session.scalar(
            select(func.count()).select_from(Event).where(*filters)
        )
        total = int(count or 0)
        sort_column = Event.start_datetime if sort_by == "date" else Event.title
        ordering = (
            sort_column.asc() if sort_order == "asc" else sort_column.desc(),
            Event.id,
        )
        is_favorite_col = (
            case((Favorite.user_id.is_not(None), True), else_=False)
            if current_user_id is not None
            else cast(False, Boolean)
        )
        query = (
            select(Event, is_favorite_col.label("is_favorite"))
            .options(joinedload(Event.organizer))
            .where(*filters)
        )
        if current_user_id is not None:
            query = query.outerjoin(
                Favorite,
                (Favorite.event_id == Event.id) & (Favorite.user_id == current_user_id),
            )
        query = query.order_by(*ordering).offset((page - 1) * limit).limit(limit)
        result = await self.session.execute(query)
        rows = [(row[0], bool(row[1])) for row in result.all()]
        return rows, total, ceil(total / limit) if total else 1

    async def find_by_participant(
        self,
        user_id: uuid.UUID,
        *,
        current_user_id: uuid.UUID | None = None,
        status: EventStatus | None = None,
        page: int = 1,
        limit: int = 20,
        sort_by: Literal["date", "name"] = "date",
        sort_order: Literal["asc", "desc"] = "desc",
    ) -> tuple[Sequence[tuple[Event, bool, Any]], int, int]:
        from app.modules.bookings.models import Booking
        from app.modules.favorites.models import Favorite

        sort_column = Event.start_datetime if sort_by == "date" else Event.title
        ordering = (
            sort_column.asc() if sort_order == "asc" else sort_column.desc(),
            Event.id,
        )
        ranked_bookings = (
            select(
                Booking.event_id.label("event_id"),
                Booking.status.label("booking_status"),
                func.row_number()
                .over(
                    partition_by=Booking.event_id,
                    order_by=(Booking.created_at.desc(), Booking.id.desc()),
                )
                .label("rn"),
            )
            .where(Booking.user_id == user_id)
            .subquery()
        )
        latest_booking = (
            select(
                ranked_bookings.c.event_id,
                ranked_bookings.c.booking_status,
            )
            .where(ranked_bookings.c.rn == 1)
            .subquery()
        )
        base_filters: list[ColumnElement[bool]] = [Event.is_deleted.is_(False)]
        if status is not None:
            base_filters.append(Event.status == status)
        count = await self.session.scalar(
            select(func.count(Event.id))
            .select_from(Event)
            .join(latest_booking, latest_booking.c.event_id == Event.id)
            .where(*base_filters)
        )
        total = int(count or 0)
        is_favorite_col = (
            case((Favorite.user_id.is_not(None), True), else_=False)
            if current_user_id is not None
            else cast(False, Boolean)
        )
        query = (
            select(
                Event,
                is_favorite_col.label("is_favorite"),
                latest_booking.c.booking_status.label("user_booking_status"),
            )
            .join(latest_booking, latest_booking.c.event_id == Event.id)
            .options(joinedload(Event.organizer))
            .where(*base_filters)
        )
        if current_user_id is not None:
            query = query.outerjoin(
                Favorite,
                (Favorite.event_id == Event.id) & (Favorite.user_id == current_user_id),
            )
        query = query.order_by(*ordering).offset((page - 1) * limit).limit(limit)
        result = await self.session.execute(query)
        rows = [(row[0], bool(row[1]), row[2]) for row in result.all()]
        return rows, total, ceil(total / limit) if total else 1

    async def get_owned_event(
        self, event_id: uuid.UUID, organizer_id: uuid.UUID
    ) -> Event | None:
        result = await self.session.execute(
            select(Event).where(
                Event.id == event_id,
                Event.organizer_id == organizer_id,
                Event.is_deleted.is_(False),
            )
        )
        return result.scalar_one_or_none()

    async def get_active_booking_user_ids(self, event_id: uuid.UUID) -> list[uuid.UUID]:
        from app.modules.bookings.models import ACTIVE_BOOKING_STATUSES, Booking

        result = await self.session.scalars(
            select(func.distinct(Booking.user_id)).where(
                Booking.event_id == event_id,
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
            )
        )
        return list(result.all())

    async def start_due_events(self, now: datetime) -> list[uuid.UUID]:
        result = await self.session.execute(
            update(Event)
            .where(
                Event.status == EventStatus.PUBLISHED,
                Event.start_datetime <= now,
                Event.end_datetime > now,
                Event.is_deleted.is_(False),
            )
            .values(status=EventStatus.ONGOING)
            .returning(Event.id)
            .execution_options(synchronize_session=False)
        )
        return list(result.scalars().all())

    async def list_active_for_organizer(
        self, organizer_id: uuid.UUID
    ) -> Sequence[Event]:
        result = await self.session.execute(
            select(Event).where(
                Event.organizer_id == organizer_id,
                Event.is_deleted.is_(False),
                Event.status.in_(
                    (
                        EventStatus.ON_MODERATION,
                        EventStatus.PUBLISHED,
                        EventStatus.ONGOING,
                    )
                ),
            )
        )
        return result.scalars().all()

    async def has_duplicate_event(
        self,
        *,
        organizer_id: uuid.UUID,
        start_datetime: datetime,
        city: str,
        address: str,
        exclude_event_id: uuid.UUID | None = None,
    ) -> bool:
        filters = [
            Event.organizer_id == organizer_id,
            Event.is_deleted.is_(False),
            Event.status.in_(
                (
                    EventStatus.ON_MODERATION,
                    EventStatus.PUBLISHED,
                    EventStatus.ONGOING,
                )
            ),
            Event.start_datetime == start_datetime,
            func.lower(Event.city) == city.strip().lower(),
            func.lower(Event.address) == address.strip().lower(),
        ]
        if exclude_event_id is not None:
            filters.append(Event.id != exclude_event_id)
        count = await self.session.scalar(select(func.count(Event.id)).where(*filters))
        return bool(count and count > 0)

    async def list_for_moderation(
        self,
        *,
        status: EventStatus | None = EventStatus.ON_MODERATION,
        query: str | None = None,
        sort_by: Literal[
            "created_at", "start_datetime", "title", "cost", "distance"
        ] = ("created_at"),
        descending: bool = False,
        origin: tuple[float, float] | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> tuple[Sequence[Event], int, int]:
        filters: list[ColumnElement[bool]] = [Event.is_deleted.is_(False)]
        if status is not None:
            filters.append(Event.status == status)
        if query and query.strip():
            pattern = _contains_pattern(query.strip())
            full_name = func.concat_ws(" ", User.first_name, User.last_name)
            filters.append(
                or_(
                    Event.title.ilike(pattern, escape=LIKE_ESCAPE),
                    Event.game_title.ilike(pattern, escape=LIKE_ESCAPE),
                    full_name.ilike(pattern, escape=LIKE_ESCAPE),
                )
            )

        sort_columns: dict[str, Any] = {
            "created_at": Event.created_at,
            "start_datetime": Event.start_datetime,
            "title": func.lower(Event.title),
            "cost": Event.entry_cost,
        }
        if origin is not None:
            sort_columns["distance"] = func.earth_distance(
                func.ll_to_earth(Event.lat, Event.lon),
                func.ll_to_earth(origin[0], origin[1]),
            )
        column = sort_columns.get(sort_by)
        if column is None:
            raise ValueError("lat and lon are required to sort by distance")

        total = int(
            await self.session.scalar(
                select(func.count(Event.id))
                .select_from(Event)
                .join(Event.organizer)
                .where(*filters)
            )
            or 0
        )
        result = await self.session.execute(
            select(Event)
            .join(Event.organizer)
            .options(contains_eager(Event.organizer), selectinload(Event.moderated_by))
            .where(*filters)
            .order_by(column.desc() if descending else column.asc(), Event.id.asc())
            .offset((page - 1) * limit)
            .limit(limit)
        )
        return result.scalars().all(), total, ceil(total / limit) if total else 1

    async def complete_due_events(self, now: datetime) -> list[CompletedEventRow]:
        result = await self.session.execute(
            update(Event)
            .where(
                Event.status.in_((EventStatus.PUBLISHED, EventStatus.ONGOING)),
                Event.end_datetime <= now,
                Event.is_deleted.is_(False),
            )
            .values(status=EventStatus.COMPLETED)
            .returning(Event.id, Event.organizer_id, Event.title, Event.end_datetime)
            .execution_options(synchronize_session=False)
        )
        return [CompletedEventRow(*row) for row in result.all()]

    async def get_attended_user_ids(
        self, event_ids: Sequence[uuid.UUID]
    ) -> dict[uuid.UUID, list[uuid.UUID]]:
        from app.modules.bookings.models import Booking, BookingStatus

        if not event_ids:
            return {}
        result = await self.session.execute(
            select(Booking.event_id, Booking.user_id).where(
                Booking.event_id.in_(event_ids),
                Booking.status == BookingStatus.ATTENDED,
            )
        )
        attended: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
        for event_id, user_id in result.all():
            attended[event_id].append(user_id)
        return dict(attended)

    async def cancel_event(self, event: Event) -> Event:
        from app.modules.bookings.models import (
            ACTIVE_BOOKING_STATUSES,
            Booking,
            BookingStatus,
        )

        event.status = EventStatus.CANCELLED
        event.current_confirmed = 0
        event.promoted_to_datetime = None
        self.session.add(event)
        await self.session.execute(
            update(Booking)
            .where(
                Booking.event_id == event.id,
                Booking.status.in_(ACTIVE_BOOKING_STATUSES),
            )
            .values(
                status=BookingStatus.CANCELLED_BY_SYSTEM,
                is_preapproved=False,
                preapproved_at=None,
            )
        )
        await self.session.flush()
        return event

    async def lock_expired_on_moderation(self, now: datetime) -> Sequence[Event]:
        result = await self.session.execute(
            select(Event)
            .where(
                Event.status == EventStatus.ON_MODERATION,
                Event.start_datetime <= now,
                Event.is_deleted.is_(False),
            )
            .order_by(Event.start_datetime.asc(), Event.id.asc())
            .with_for_update(skip_locked=True)
        )
        return result.scalars().all()

    async def has_started_event_in_attendance_window(
        self, organizer_id: uuid.UUID, now: datetime
    ) -> bool:
        from app.modules.events.models import REVIEW_WINDOW

        cutoff = now - REVIEW_WINDOW
        count = await self.session.scalar(
            select(func.count(Event.id)).where(
                Event.organizer_id == organizer_id,
                Event.is_deleted.is_(False),
                Event.status.in_(
                    (EventStatus.PUBLISHED, EventStatus.ONGOING, EventStatus.COMPLETED)
                ),
                Event.start_datetime <= now,
                Event.end_datetime > cutoff,
            )
        )
        return bool(count)

    async def anonymize_past_events_for_deleted_organizer(
        self, organizer_id: uuid.UUID
    ) -> list[str]:
        """SRS 3.8.4.2: redact address/description and clear photos of deleted user's past events."""
        result = await self.session.execute(
            select(Event).where(
                Event.organizer_id == organizer_id,
                Event.is_deleted.is_(False),
            )
        )
        photo_urls: list[str] = []
        for event in result.scalars().all():
            if event.photo_url:
                photo_urls.append(event.photo_url)
            event.address = "[removed]"
            event.description = "[removed]"
            event.location_name = None
            event.photo_url = None
            self.session.add(event)
        await self.session.flush()
        return photo_urls
