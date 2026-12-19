import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventStatus
from app.modules.users.models import User


async def _create_published_event(
    db_session: AsyncSession,
    organizer_id: uuid.UUID,
    *,
    title: str,
    days_ahead: int,
) -> Event:
    start_dt = datetime.now(UTC) + timedelta(days=days_ahead)
    event = Event(
        organizer_id=organizer_id,
        title=title,
        description="Board game night",
        game_title="Azul",
        address="Main st 10",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=start_dt,
        end_datetime=start_dt + timedelta(hours=3),
        min_players=2,
        max_players=4,
        current_confirmed=0,
        entry_cost=Decimal("0.00"),
        status=EventStatus.PUBLISHED,
    )
    db_session.add(event)
    await db_session.commit()
    await db_session.refresh(event)
    return event


@pytest.mark.asyncio
async def test_favorites_http_lifecycle_sorting_and_errors(
    async_client: AsyncClient, create_mock_user, db_session: AsyncSession
) -> None:
    organizer, _ = await create_mock_user()
    player, token = await create_mock_user()
    headers = {"Authorization": f"Bearer {token}"}

    event_alpha = await _create_published_event(
        db_session, organizer.id, title="Alpha Catan", days_ahead=3
    )
    event_zulu = await _create_published_event(
        db_session, organizer.id, title="Zulu Ticket to Ride", days_ahead=1
    )

    try:
        # Missing event -> 404
        missing_res = await async_client.post(
            f"/api/v1/events/{uuid.uuid7()}/favorite", headers=headers
        )
        assert missing_res.status_code == 404

        # Add both events
        add_alpha = await async_client.post(
            f"/api/v1/events/{event_alpha.id}/favorite", headers=headers
        )
        assert add_alpha.status_code == 204
        add_zulu = await async_client.post(
            f"/api/v1/events/{event_zulu.id}/favorite", headers=headers
        )
        assert add_zulu.status_code == 204

        # Duplicate -> 409
        dup_res = await async_client.post(
            f"/api/v1/events/{event_alpha.id}/favorite", headers=headers
        )
        assert dup_res.status_code == 409

        # List sorted by name asc
        by_name_asc = await async_client.get(
            "/api/v1/users/me/favorites",
            headers=headers,
            params={"sort_by": "name", "sort_order": "asc", "page": 1, "limit": 10},
        )
        assert by_name_asc.status_code == 200
        body = by_name_asc.json()
        assert body["total"] == 2
        assert body["total_pages"] == 1
        assert [item["title"] for item in body["items"]] == [
            "Alpha Catan",
            "Zulu Ticket to Ride",
        ]
        assert all(item["is_favorite"] is True for item in body["items"])

        # List sorted by date asc (event_alpha was added to favorites before event_zulu)
        by_date_asc = await async_client.get(
            "/api/v1/users/me/favorites",
            headers=headers,
            params={"sort_by": "date", "sort_order": "asc"},
        )
        assert by_date_asc.status_code == 200
        assert [item["id"] for item in by_date_asc.json()["items"]] == [
            str(event_alpha.id),
            str(event_zulu.id),
        ]

        # List sorted by date desc (event_zulu was added last)
        by_date_desc = await async_client.get(
            "/api/v1/users/me/favorites",
            headers=headers,
            params={"sort_by": "date", "sort_order": "desc"},
        )
        assert by_date_desc.status_code == 200
        assert [item["id"] for item in by_date_desc.json()["items"]] == [
            str(event_zulu.id),
            str(event_alpha.id),
        ]

        # Remove one favorite
        rem_res = await async_client.delete(
            f"/api/v1/events/{event_alpha.id}/favorite", headers=headers
        )
        assert rem_res.status_code == 204

        # Removing again -> 404
        rem_again = await async_client.delete(
            f"/api/v1/events/{event_alpha.id}/favorite", headers=headers
        )
        assert rem_again.status_code == 404

        # Only zulu remains
        after_remove = await async_client.get(
            "/api/v1/users/me/favorites", headers=headers
        )
        assert after_remove.status_code == 200
        assert [item["id"] for item in after_remove.json()["items"]] == [
            str(event_zulu.id)
        ]
    finally:
        await db_session.execute(
            delete(Event).where(Event.id.in_([event_alpha.id, event_zulu.id]))
        )
        await db_session.execute(
            delete(User).where(User.id.in_([organizer.id, player.id]))
        )
        await db_session.commit()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", list(EventStatus))
async def test_any_event_the_user_can_open_can_be_favorited(
    async_client: AsyncClient,
    create_mock_user,
    db_session: AsyncSession,
    status: EventStatus,
) -> None:
    organizer, organizer_token = await create_mock_user()
    player, player_token = await create_mock_user()
    admin, admin_token = await create_mock_user(is_superuser=True)
    event = await _create_published_event(
        db_session, organizer.id, title="Status check", days_ahead=3
    )
    event.status = status
    await db_session.commit()
    is_public = status in (
        EventStatus.PUBLISHED,
        EventStatus.ONGOING,
        EventStatus.COMPLETED,
    )

    try:
        for token, can_open in (
            (organizer_token, True),
            (admin_token, True),
            (player_token, is_public),
        ):
            headers = {"Authorization": f"Bearer {token}"}
            added = await async_client.post(
                f"/api/v1/events/{event.id}/favorite", headers=headers
            )
            assert added.status_code == (204 if can_open else 404)
            listed = await async_client.get(
                "/api/v1/users/me/favorites", headers=headers
            )
            assert [item["id"] for item in listed.json()["items"]] == (
                [str(event.id)] if can_open else []
            )
    finally:
        await db_session.execute(delete(Event).where(Event.id == event.id))
        await db_session.execute(
            delete(User).where(User.id.in_([organizer.id, player.id, admin.id]))
        )
        await db_session.commit()
