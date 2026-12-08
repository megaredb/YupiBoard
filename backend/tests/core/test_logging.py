import json
import logging
import sys
import uuid

import pytest
from httpx import AsyncClient

from app.core.logging import JsonLogFormatter, configure_logging, correlation_id_var


def test_json_log_formatter_includes_structured_fields_and_exception() -> None:
    formatter = JsonLogFormatter()
    token = correlation_id_var.set("req-abc-123")
    try:
        try:
            raise ValueError("boom")
        except ValueError:
            exc_info = sys.exc_info()

        record = logging.LogRecord(
            name="yupiboard.http",
            level=logging.ERROR,
            pathname=__file__,
            lineno=10,
            msg="request failed",
            args=(),
            exc_info=exc_info,
        )
        record.client_ip = "127.0.0.1"
        record.method = "GET"
        record.path = "/api/v1/health"
        record.status_code = 500
        record.latency_ms = 12.34

        payload = json.loads(formatter.format(record))
        assert payload["level"] == "ERROR"
        assert payload["logger"] == "yupiboard.http"
        assert payload["message"] == "request failed"
        assert payload["correlation_id"] == "req-abc-123"
        assert payload["client_ip"] == "127.0.0.1"
        assert payload["method"] == "GET"
        assert payload["path"] == "/api/v1/health"
        assert payload["status_code"] == 500
        assert payload["latency_ms"] == 12.34
        assert "ValueError: boom" in payload["exception"]
    finally:
        correlation_id_var.reset(token)


def test_configure_logging_is_idempotent() -> None:
    logger = logging.getLogger("yupiboard")
    before = len(logger.handlers)
    configure_logging()
    configure_logging()
    assert len(logger.handlers) == max(before, 1)


@pytest.mark.asyncio
async def test_request_id_header_propagated_and_generated(
    async_client: AsyncClient,
) -> None:
    res_propagated = await async_client.get(
        "/api/v1/health", headers={"X-Request-ID": "custom-trace-42"}
    )
    assert res_propagated.status_code == 200
    assert res_propagated.headers["X-Request-ID"] == "custom-trace-42"

    res_generated = await async_client.get("/api/v1/health")
    assert res_generated.status_code == 200
    generated_id = res_generated.headers.get("X-Request-ID")
    assert generated_id is not None
    uuid.UUID(generated_id)
