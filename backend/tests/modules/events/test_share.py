import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event, EventStatus
from app.modules.users.models import User


async def _make_event(
    db_session: AsyncSession,
    organizer_id: uuid.UUID,
    *,
    title: str = 'Catan <Night> & "Snacks"',
    game_title: str = "Catan",
    status: EventStatus = EventStatus.PUBLISHED,
    entry_cost: Decimal = Decimal("150.00"),
    photo_url: str | None = "/media/events/catan.webp",
    is_deleted: bool = False,
) -> Event:
    start_dt = datetime.now(UTC) + timedelta(days=2)
    event = Event(
        organizer_id=organizer_id,
        title=title,
        description="Friendly board game session",
        game_title=game_title,
        address="Khreshchatyk 1",
        city="Kyiv",
        lat=50.45,
        lon=30.52,
        start_datetime=start_dt,
        end_datetime=start_dt + timedelta(hours=3),
        min_players=2,
        max_players=5,
        current_confirmed=2,
        entry_cost=entry_cost,
        photo_url=photo_url,
        status=status,
        is_deleted=is_deleted,
    )
    db_session.add(event)
    await db_session.commit()
    await db_session.refresh(event)
    return event


@pytest.mark.asyncio
async def test_share_event_preview_published_with_escaping_and_image(
    async_client: AsyncClient, create_mock_user, db_session: AsyncSession
) -> None:
    organizer, _ = await create_mock_user()
    event = await _make_event(db_session, organizer.id)
    try:
        response = await async_client.get(f"/share/events/{event.id}")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

        html_body = response.text
        assert 'property="og:type" content="website"' in html_body
        assert (
            'property="og:title" content="Catan &lt;Night&gt; &amp; &quot;Snacks&quot; — YupiBoard"'
            in html_body
        )
        assert "3/5 seats free" in html_body
        assert "150.00 UAH" in html_body
        assert 'property="og:image"' in html_body
        assert "/media/events/catan.webp" in html_body
        assert 'name="twitter:card" content="summary_large_image"' in html_body
        assert f'/events/{event.id}"' in html_body
        assert 'property="og:url" content="https://' in html_body
        assert f'/share/events/{event.id}"' in html_body
        assert 'property="og:site_name" content="YupiBoard"' in html_body
        assert 'http-equiv="refresh"' in html_body

        head = await async_client.head(f"/share/events/{event.id}")
        assert head.status_code == 200
    finally:
        await db_session.execute(delete(Event).where(Event.id == event.id))
        await db_session.execute(delete(User).where(User.id == organizer.id))
        await db_session.commit()


@pytest.mark.asyncio
async def test_share_event_preview_completed_free_without_photo(
    async_client: AsyncClient, create_mock_user, db_session: AsyncSession
) -> None:
    organizer, _ = await create_mock_user()
    event = await _make_event(
        db_session,
        organizer.id,
        title="Archive Wingspan",
        status=EventStatus.COMPLETED,
        entry_cost=Decimal("0.00"),
        photo_url=None,
    )
    try:
        response = await async_client.get(f"/share/events/{event.id}")
        assert response.status_code == 200
        assert "Archive Wingspan — YupiBoard" in response.text
        assert "Free" in response.text
        assert 'property="og:image"' not in response.text
        assert 'name="twitter:card" content="summary"' in response.text
    finally:
        await db_session.execute(delete(Event).where(Event.id == event.id))
        await db_session.execute(delete(User).where(User.id == organizer.id))
        await db_session.commit()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("event_status", "is_deleted"),
    [
        (EventStatus.ON_MODERATION, False),
        (EventStatus.CANCELLED, False),
        (EventStatus.REJECTED, False),
        (EventStatus.PUBLISHED, True),
    ],
)
async def test_share_event_preview_unavailable_statuses_return_404(
    async_client: AsyncClient,
    create_mock_user,
    db_session: AsyncSession,
    event_status: EventStatus,
    is_deleted: bool,
) -> None:
    organizer, _ = await create_mock_user()
    event = await _make_event(
        db_session, organizer.id, status=event_status, is_deleted=is_deleted
    )
    try:
        response = await async_client.get(f"/share/events/{event.id}")
        assert response.status_code == 404
        assert "Event is not available" in response.text
        assert 'name="robots" content="noindex"' in response.text
    finally:
        await db_session.execute(delete(Event).where(Event.id == event.id))
        await db_session.execute(delete(User).where(User.id == organizer.id))
        await db_session.commit()


@pytest.mark.asyncio
async def test_share_event_preview_missing_event_returns_404(
    async_client: AsyncClient,
) -> None:
    response = await async_client.get(f"/share/events/{uuid.uuid7()}")
    assert response.status_code == 404
    assert "Event is not available" in response.text
