from app.modules.events.models import Event, EventStatus
from app.modules.users.models import User

# Only the organizer and administrators can see events in these statuses.
PRIVATE_EVENT_STATUSES = (
    EventStatus.ON_MODERATION,
    EventStatus.REJECTED,
    EventStatus.CANCELLED,
)


def can_view_event(event: Event, user: User | None) -> bool:
    if event.is_deleted:
        return False
    if event.status not in PRIVATE_EVENT_STATUSES:
        return True
    return user is not None and (user.id == event.organizer_id or user.is_superuser)
