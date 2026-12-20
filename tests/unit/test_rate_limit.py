from fastapi import FastAPI
from fastapi.testclient import TestClient

from yieldops.api.rate_limit import (
    MAX_TRACKED_CLIENTS,
    RateLimitMiddleware,
    load_rate_limit,
)


def _app(limit: int = 2) -> FastAPI:
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, limit=limit, window_seconds=60)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready")
    def ready() -> dict[str, str]:
        return {"status": "ready"}

    @app.get("/resource")
    def resource() -> dict[str, str]:
        return {"status": "ok"}

    return app


def test_limit_returns_429_and_retry_after_after_allowed_requests() -> None:
    with TestClient(_app()) as client:
        assert client.get("/resource").status_code == 200
        assert client.get("/resource").status_code == 200
        response = client.get("/resource")
    assert response.status_code == 429
    assert response.json() == {"detail": "rate limit exceeded"}
    assert 1 <= int(response.headers["retry-after"]) <= 60


def test_health_is_exempt_and_zero_disables_limit() -> None:
    with TestClient(_app(limit=1)) as client:
        assert client.get("/resource").status_code == 200
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 200
        assert client.get("/resource").status_code == 429
    with TestClient(_app(limit=0)) as client:
        assert all(client.get("/resource").status_code == 200 for _ in range(3))


def test_rate_limit_settings_validation() -> None:
    assert load_rate_limit({}) == (0, 60)
    assert load_rate_limit(
        {
            "YIELDOPS_RATE_LIMIT_REQUESTS": "12",
            "YIELDOPS_RATE_LIMIT_WINDOW_SECONDS": "30",
        }
    ) == (12, 30)
    for values in (
        {"YIELDOPS_RATE_LIMIT_REQUESTS": "nope"},
        {"YIELDOPS_RATE_LIMIT_REQUESTS": "-1"},
        {"YIELDOPS_RATE_LIMIT_WINDOW_SECONDS": "0"},
    ):
        try:
            load_rate_limit(values)
        except RuntimeError:
            pass
        else:
            raise AssertionError("invalid rate limit configuration was accepted")


def test_rate_limiter_bounds_active_client_state() -> None:
    middleware = RateLimitMiddleware(app=lambda *args: None, limit=1)

    for client_number in range(MAX_TRACKED_CLIENTS + 20):
        allowed, _ = middleware._consume(f"client-{client_number}", 100.0)
        assert allowed

    assert len(middleware._counts) == MAX_TRACKED_CLIENTS
    assert "client-0" not in middleware._counts
