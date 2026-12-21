import html
import uuid
from datetime import UTC
from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.responses import HTMLResponse

from app.core.config import settings
from app.core.media_url import resolve_media_url
from app.modules.events.dependencies import get_event_repository
from app.modules.events.models import EventStatus
from app.modules.events.repository import EventRepository

router = APIRouter(prefix="/share", tags=["share"])

_SHAREABLE_STATUSES = frozenset(
    {EventStatus.PUBLISHED, EventStatus.ONGOING, EventStatus.COMPLETED}
)


def _not_available_html() -> str:
    return (
        "<!doctype html>"
        '<html lang="en"><head>'
        '<meta charset="utf-8">'
        "<title>Event is not available — YupiBoard</title>"
        '<meta property="og:title" content="Event is not available — YupiBoard">'
        '<meta name="robots" content="noindex">'
        "</head><body><p>Event is not available.</p></body></html>"
    )


# Some crawlers send HEAD before GET and give up on an error.
@router.head("/events/{event_id}", include_in_schema=False)
@router.get(
    "/events/{event_id}",
    response_class=HTMLResponse,
    summary="Open Graph rich preview link for sharing an event in messengers (SRS 3.2.13)",
)
async def share_event_preview(
    event_id: uuid.UUID,
    event_repo: Annotated[EventRepository, Depends(get_event_repository)],
) -> HTMLResponse:
    event = await event_repo.get_by_id_with_organizer(event_id)
    if event is None or event.is_deleted or event.status not in _SHAREABLE_STATUSES:
        return HTMLResponse(
            content=_not_available_html(), status_code=status.HTTP_404_NOT_FOUND
        )

    frontend_base = settings.FRONTEND_URL.rstrip("/")
    target_url = f"{frontend_base}/events/{event.id}"
    # og:url must be the preview itself: crawlers that follow og:url (Facebook, LinkedIn)
    # would otherwise re-scrape the SPA page, which has no per-event tags.
    share_url = f"{frontend_base}/share/events/{event.id}"
    start_str = event.start_datetime.astimezone(UTC).strftime("%d.%m.%Y %H:%M UTC")
    free_seats = max(0, event.max_players - event.current_confirmed)
    cost_str = "Free" if event.entry_cost == 0 else f"{event.entry_cost:.2f} UAH"
    description = (
        f"{event.game_title} · {event.city} · {start_str} · "
        f"{free_seats}/{event.max_players} seats free · {cost_str}"
    )

    escaped_title = html.escape(f"{event.title} — YupiBoard", quote=True)
    escaped_description = html.escape(description, quote=True)
    escaped_url = html.escape(target_url, quote=True)
    escaped_share_url = html.escape(share_url, quote=True)

    image_url = resolve_media_url(event.photo_url) if event.photo_url else None
    image_meta = ""
    twitter_card = "summary"
    if image_url:
        escaped_image = html.escape(image_url, quote=True)
        image_meta = (
            f'<meta property="og:image" content="{escaped_image}">'
            f'<meta property="og:image:alt" content="{escaped_title}">'
            f'<meta name="twitter:image" content="{escaped_image}">'
        )
        twitter_card = "summary_large_image"

    body = (
        "<!doctype html>"
        '<html lang="en"><head>'
        '<meta charset="utf-8">'
        f"<title>{escaped_title}</title>"
        '<meta property="og:type" content="website">'
        '<meta property="og:site_name" content="YupiBoard">'
        f'<meta name="description" content="{escaped_description}">'
        f'<meta property="og:title" content="{escaped_title}">'
        f'<meta property="og:description" content="{escaped_description}">'
        f'<meta property="og:url" content="{escaped_share_url}">'
        f'<link rel="canonical" href="{escaped_url}">'
        f"{image_meta}"
        f'<meta name="twitter:card" content="{twitter_card}">'
        f'<meta name="twitter:title" content="{escaped_title}">'
        f'<meta name="twitter:description" content="{escaped_description}">'
        f'<meta http-equiv="refresh" content="0;url={escaped_url}">'
        "</head><body>"
        f'<p>Redirecting to <a href="{escaped_url}">{escaped_title}</a>...</p>'
        "</body></html>"
    )
    return HTMLResponse(content=body, status_code=status.HTTP_200_OK)
