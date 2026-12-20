"""Small in-process fixed-window request limiter for trusted single-process use."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable

from starlette.types import ASGIApp, Receive, Scope, Send

MAX_TRACKED_CLIENTS = 10_000


class RateLimitMiddleware:
    """Limit requests by direct client address; zero disables the limiter."""

    def __init__(
        self,
        app: ASGIApp,
        limit: int = 0,
        window_seconds: int = 60,
        clock: Callable[[], float] = time.monotonic,
        store=None,
    ) -> None:
        if limit < 0 or window_seconds <= 0:
            raise ValueError("limit must be non-negative and window must be positive")
        self.app = app
        self.limit = limit
        self.window_seconds = window_seconds
        self.clock = clock
        self.store = store
        self._counts: dict[str, tuple[int, float]] = {}
        self._lock = asyncio.Lock()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope.get("path") in {"/health", "/ready"}
            or not self.limit
        ):
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        key = client[0] if client else "unknown"
        if self.store is not None:
            try:
                allowed, retry_after = await asyncio.to_thread(
                    self.store.consume, key, self.limit, self.window_seconds
                )
            except Exception:
                body = b'{"detail":"rate limit storage unavailable"}'
                await send(
                    {
                        "type": "http.response.start",
                        "status": 503,
                        "headers": [(b"content-type", b"application/json")],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return
        else:
            now = self.clock()
            async with self._lock:
                allowed, retry_after = self._consume(key, now)

        if not allowed:
            body = b'{"detail":"rate limit exceeded"}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 429,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                        (b"retry-after", str(retry_after).encode("ascii")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        await self.app(scope, receive, send)

    def _consume(self, key: str, now: float) -> tuple[bool, int]:
        """Apply a window update while bounding per-process address state."""
        stored = self._counts.get(key)
        if stored is None:
            if len(self._counts) >= MAX_TRACKED_CLIENTS:
                self._counts = {
                    address: item
                    for address, item in self._counts.items()
                    if now - item[1] < self.window_seconds
                }
                if len(self._counts) >= MAX_TRACKED_CLIENTS:
                    oldest = min(
                        self._counts, key=lambda address: self._counts[address][1]
                    )
                    del self._counts[oldest]
            count, start = 0, now
        else:
            count, start = stored
            if now - start >= self.window_seconds:
                count, start = 0, now

        if count >= self.limit:
            retry_after = max(1, int(self.window_seconds - (now - start) + 0.999))
            return False, retry_after
        self._counts[key] = (count + 1, start)
        return True, 0


def load_rate_limit(environment: dict[str, str]) -> tuple[int, int]:
    """Read optional request limit settings, validating malformed values early."""
    try:
        limit = int(environment.get("YIELDOPS_RATE_LIMIT_REQUESTS", "0"))
        window = int(environment.get("YIELDOPS_RATE_LIMIT_WINDOW_SECONDS", "60"))
    except ValueError as exc:
        raise RuntimeError("rate limit settings must be integers") from exc
    if limit < 0 or window <= 0:
        raise RuntimeError(
            "rate limit must be non-negative and window must be positive"
        )
    return limit, window
