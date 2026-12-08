from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.bookings.models import BookingStatus
from app.modules.events.models import Event, EventStatus
from app.modules.notifications.models import Notification
from app.modules.users.models import User


@pytest.mark.asyncio
async def test_bookings_and_reviews_end_to_end_http_flow(
    async_client: AsyncClient, create_mock_user, db_session: AsyncSession
) -> None:
    organizer, org_token = await create_mock_user(first_name="Host", last_name="One")
    player1, p1_token = await create_mock_user(first_name="Alice", last_name="P1")
    player2, p2_token = await create_mock_user(first_name="Bob", last_name="P2")
    player3, p3_token = await create_mock_user(first_name="Cara", last_name="P3")
    player4, p4_token = await create_mock_user(first_name="Dan", last_name="P4")

    org_headers = {"Authorization": f"Bearer {org_token}"}
    p1_headers = {"Authorization": f"Bearer {p1_token}"}
    p2_headers = {"Authorization": f"Bearer {p2_token}"}
    p3_headers = {"Authorization": f"Bearer {p3_token}"}
    p4_headers = {"Authorization": f"Bearer {p4_token}"}

    start_dt = datetime.now(UTC) + timedelta(days=2)
    event = Event(
        organizer_id=organizer.id,
        title="Scythe Championship",
        description="Full HTTP lifecycle test",
        game_title="Scythe",
        address="Khreshchatyk 5",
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
        is_verified=True,
    )
    db_session.add(event)
    await db_session.commit()
    await db_session.refresh(event)

    try:
        # 4 players apply
        b1_res = await async_client.post(
            f"/api/v1/events/{event.id}/bookings", headers=p1_headers
        )
        assert b1_res.status_code == 201
        b1_id = b1_res.json()["booking_id"]

        b2_res = await async_client.post(
            f"/api/v1/events/{event.id}/bookings", headers=p2_headers
        )
        assert b2_res.status_code == 201
        b2_id = b2_res.json()["booking_id"]

        b3_res = await async_client.post(
            f"/api/v1/events/{event.id}/bookings", headers=p3_headers
        )
        assert b3_res.status_code == 201

        b4_res = await async_client.post(
            f"/api/v1/events/{event.id}/bookings", headers=p4_headers
        )
        assert b4_res.status_code == 201

        # Player lists their own bookings
        my_bookings = await async_client.get(
            "/api/v1/bookings/me",
            headers=p1_headers,
            params={"status": BookingStatus.PENDING.value, "sort_by": "name"},
        )
        assert my_bookings.status_code == 200
        assert my_bookings.json()["total"] == 1

        # Organizer lists event bookings
        event_bookings = await async_client.get(
            f"/api/v1/events/{event.id}/bookings",
            headers=org_headers,
            params={"sort_by": "date", "sort_order": "asc"},
        )
        assert event_bookings.status_code == 200
        assert event_bookings.json()["total"] == 4

        # Organizer approves player1, rejects player2 with reason
        app_res = await async_client.post(
            f"/api/v1/events/{event.id}/bookings/{b1_id}/approve",
            headers=org_headers,
        )
        assert app_res.status_code == 200
        assert app_res.json()["status"] == BookingStatus.CONFIRMED.value

        rej_res = await async_client.post(
            f"/api/v1/events/{event.id}/bookings/{b2_id}/reject",
            headers=org_headers,
            json={"reason": "Beginner table only"},
        )
        assert rej_res.status_code == 200
        assert rej_res.json()["status"] == BookingStatus.REJECTED.value
        assert rej_res.json()["rejection_reason"] == "Beginner table only"

        # Player3 cancels via POST /me/cancel, Player4 cancels via DELETE /me
        c3_res = await async_client.post(
            f"/api/v1/events/{event.id}/bookings/me/cancel", headers=p3_headers
        )
        assert c3_res.status_code == 200
        assert c3_res.json()["status"] == BookingStatus.CANCELLED_BY_PLAYER.value

        c4_res = await async_client.delete(
            f"/api/v1/events/{event.id}/bookings/me", headers=p4_headers
        )
        assert c4_res.status_code == 200
        assert c4_res.json()["status"] == BookingStatus.CANCELLED_BY_PLAYER.value

        # Confirmed participants list visible to confirmed player & organizer
        parts_res = await async_client.get(
            f"/api/v1/events/{event.id}/participants", headers=p1_headers
        )
        assert parts_res.status_code == 200
        assert [p["id"] for p in parts_res.json()] == [str(player1.id)]

        # Move event to COMPLETED (ended 1 hour ago) so attendance & reviews can run
        now = datetime.now(UTC)
        event.start_datetime = now - timedelta(hours=4)
        event.end_datetime = now - timedelta(hours=1)
        event.status = EventStatus.COMPLETED
        await db_session.commit()

        # Organizer marks player1 as attended
        att_res = await async_client.post(
            f"/api/v1/events/{event.id}/bookings/{b1_id}/attendance",
            headers=org_headers,
            json={"attended": True},
        )
        assert att_res.status_code == 200
        assert att_res.json()["status"] == BookingStatus.ATTENDED.value

        # Player1 checks review eligibility and rates organizer
        my_rev_before = await async_client.get(
            f"/api/v1/events/{event.id}/reviews/me", headers=p1_headers
        )
        assert my_rev_before.status_code == 200
        assert my_rev_before.json()["can_review"] is True
        assert my_rev_before.json()["reviews"] == []

        rate_org = await async_client.put(
            f"/api/v1/events/{event.id}/reviews/organizer",
            headers=p1_headers,
            json={"score": 5},
        )
        assert rate_org.status_code == 200
        assert rate_org.json()["score"] == 5

        # Organizer rates player1
        rate_player = await async_client.put(
            f"/api/v1/events/{event.id}/reviews/players/{player1.id}",
            headers=org_headers,
            json={"score": 4},
        )
        assert rate_player.status_code == 200
        assert rate_player.json()["score"] == 4

        my_rev_after = await async_client.get(
            f"/api/v1/events/{event.id}/reviews/me", headers=p1_headers
        )
        assert my_rev_after.status_code == 200
        assert len(my_rev_after.json()["reviews"]) == 1
    finally:
        user_ids = [organizer.id, player1.id, player2.id, player3.id, player4.id]
        await db_session.execute(
            delete(Notification).where(Notification.user_id.in_(user_ids))
        )
        await db_session.execute(delete(Event).where(Event.id == event.id))
        await db_session.execute(delete(User).where(User.id.in_(user_ids)))
        await db_session.commit()
