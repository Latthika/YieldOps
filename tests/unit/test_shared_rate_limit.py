from fastapi import FastAPI
from fastapi.testclient import TestClient

from yieldops.api.rate_limit import RateLimitMiddleware


def test_shared_limiter_fails_closed_and_exempts_probes():
    class UnavailableStore:
        def consume(self, *args):
            raise RuntimeError("private database details")

    app = FastAPI()
    app.add_middleware(RateLimitMiddleware, limit=2, store=UnavailableStore())

    @app.get("/{path}")
    def route(path: str):
        return {"path": path}

    with TestClient(app) as client:
        response = client.get("/resource")
        assert response.status_code == 503
        assert response.json() == {"detail": "rate limit storage unavailable"}
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 200
