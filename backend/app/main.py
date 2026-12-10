import logging
import time
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.database import async_engine
from app.core.exceptions import AppException
from app.core.logging import configure_logging, correlation_id_var
from app.core.media_url import extract_request_origin, request_origin_var
from app.core.realtime import realtime_broker
from app.core.taskiq import broker
from app.modules.events.share import router as share_router
from app.modules.router import api_router

configure_logging()
http_logger = logging.getLogger("yupiboard.http")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    # Startup actions
    if not broker.is_worker_process:
        await broker.startup()
    yield
    # Shutdown actions: cleanly dispose broker, realtime broker, and database engine
    if not broker.is_worker_process:
        await broker.shutdown()
    await realtime_broker.close()
    await async_engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def bind_request_origin(request: Request, call_next):  # type: ignore[no-untyped-def]
    origin_token = request_origin_var.set(extract_request_origin(request))
    correlation_id = request.headers.get("X-Request-ID") or str(uuid.uuid7())
    corr_token = correlation_id_var.set(correlation_id)
    started = time.perf_counter()
    try:
        response = await call_next(request)
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = correlation_id
        client_ip = request.headers.get("X-Forwarded-For", "").split(",")[
            0
        ].strip() or (request.client.host if request.client else "unknown")
        http_logger.info(
            "%s %s -> %s",
            request.method,
            request.url.path,
            response.status_code,
            extra={
                "client_ip": client_ip,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
            },
        )
        return response
    finally:
        correlation_id_var.reset(corr_token)
        request_origin_var.reset(origin_token)


@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    content: dict[str, object] = {"detail": exc.detail}
    if exc.code:
        content["code"] = exc.code
    if exc.extra:
        content["extra"] = exc.extra
    return JSONResponse(
        status_code=exc.status_code,
        content=content,
        headers=exc.headers,
    )


# Mount media storage for local development
media_path = Path(settings.MEDIA_DIR)
media_path.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.MEDIA_DIR), name="media")

# Include API and public share-preview routers
app.include_router(share_router)
app.include_router(api_router)
