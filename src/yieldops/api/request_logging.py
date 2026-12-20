"""Structured HTTP request logs that deliberately exclude request content."""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime
from time import perf_counter
from typing import Any
from uuid import uuid4


class JsonEventFormatter(logging.Formatter):
    """Serialize only the explicitly prepared event object."""

    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(record.yieldops_event, sort_keys=True, separators=(",", ":"))


def configure_request_logger() -> logging.Logger:
    logger = logging.getLogger("yieldops.http")
    logger.propagate = False
    level_name = os.environ.get("YIELDOPS_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    logger.setLevel(level if isinstance(level, int) else logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonEventFormatter())
        logger.addHandler(handler)
    return logger


class RequestLoggingMiddleware:
    """Log method, path, status, duration, and generated correlation ID only."""

    def __init__(self, app: Any, logger: logging.Logger) -> None:
        self.app = app
        self.logger = logger

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        started = perf_counter()
        status_code = 500

        async def send_with_request_id(message: dict[str, Any]) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                headers = [
                    (name, value)
                    for name, value in message.get("headers", [])
                    if name.lower() != b"x-request-id"
                ]
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception as exc:
            self._log_event(
                request_id,
                scope,
                status_code,
                started,
                error_type=type(exc).__name__,
            )
            raise
        else:
            self._log_event(request_id, scope, status_code, started)

    def _log_event(
        self,
        request_id: str,
        scope: dict[str, Any],
        status_code: int,
        started: float,
        *,
        error_type: str | None = None,
    ) -> None:
        event: dict[str, object] = {
            "timestamp_utc": datetime.now(UTC).isoformat(),
            "event": "http_request",
            "request_id": request_id,
            "method": scope.get("method", "UNKNOWN"),
            "path": scope.get("path", "/"),
            "status_code": status_code,
            "duration_ms": round((perf_counter() - started) * 1000, 3),
        }
        subject = scope.get("state", {}).get("api_subject")
        if subject is not None:
            event["api_subject"] = subject
        if error_type is not None:
            event["error_type"] = error_type
        self.logger.info("http_request", extra={"yieldops_event": event})
