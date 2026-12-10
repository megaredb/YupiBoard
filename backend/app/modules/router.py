from fastapi import APIRouter

from app.modules.auth.router import router as auth_router
from app.modules.bookings.router import router as bookings_router
from app.modules.events.router import router as events_router
from app.modules.favorites.router import router as favorites_router
from app.modules.health.router import router as health_router
from app.modules.locations.router import router as locations_router
from app.modules.maintenance.router import router as maintenance_router
from app.modules.moderation.router import router as moderation_router
from app.modules.notifications.router import router as notifications_router
from app.modules.promotions.router import router as promotions_router
from app.modules.reviews.router import router as reviews_router
from app.modules.subscriptions.router import router as subscriptions_router
from app.modules.users.router import router as users_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(events_router)
api_router.include_router(bookings_router)
api_router.include_router(favorites_router)
api_router.include_router(locations_router)
api_router.include_router(maintenance_router)
api_router.include_router(moderation_router)
api_router.include_router(notifications_router)
api_router.include_router(promotions_router)
api_router.include_router(reviews_router)
api_router.include_router(subscriptions_router)
