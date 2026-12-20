import json
import logging
import re

from fastapi.testclient import TestClient

from yieldops.api import main
from yieldops.api.request_logging import configure_request_logger
from yieldops.api.security import load_api_access


class EventCapture(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.events: list[dict[str, object]] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.events.append(record.yieldops_event)


def test_request_logs_are_structured_and_do_not_include_secrets(monkeypatch) -> None:
    secret_key = "DO_NOT_LOG_API_KEY_" * 3
    secret_prompt = "DO_NOT_LOG_PRIVATE_PROMPT"
    monkeypatch.setattr(
        main, "api_access", load_api_access({"YIELDOPS_API_KEY": secret_key})
    )
    logger = configure_request_logger()
    capture = EventCapture()
    logger.addHandler(capture)
    try:
        client = TestClient(main.app)
        rejected = client.post(
            "/v1/inference",
            headers={"Authorization": "Bearer wrong-key"},
            json={"prompt": secret_prompt},
        )
        accepted = client.post(
            "/v1/inference",
            headers={"Authorization": f"Bearer {secret_key}"},
            json={"prompt": secret_prompt},
        )
    finally:
        logger.removeHandler(capture)

    assert rejected.status_code == 401
    assert accepted.status_code == 200
    assert len(capture.events) == 2
    assert [event["status_code"] for event in capture.events] == [401, 200]
    assert "api_subject" not in capture.events[0]
    assert capture.events[1]["api_subject"] == "legacy-admin"
    for response, event in zip((rejected, accepted), capture.events):
        assert response.headers["x-request-id"] == event["request_id"]
        assert re.fullmatch(r"[0-9a-f-]{36}", str(event["request_id"]))
        encoded = json.dumps(event)
        assert secret_key not in encoded
        assert secret_prompt not in encoded
        assert "authorization" not in encoded.lower()
