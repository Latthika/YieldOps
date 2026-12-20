import json

import httpx
import pytest

from yieldops.agents.reasoning import OpenAICompatibleReasoner


def test_narrative_retries_transient_errors(monkeypatch):
    attempts = []
    delays = []
    real_client = httpx.Client

    def handler(request):
        attempts.append(request)
        if len(attempts) == 1:
            raise httpx.ConnectError("unavailable", request=request)
        if len(attempts) == 2:
            return httpx.Response(503)
        content = json.dumps(
            {"summary": "Observed requests.", "evidence_keys": ["count"]}
        )
        return httpx.Response(
            200, json={"choices": [{"message": {"content": content}}]}
        )

    monkeypatch.setattr(
        "yieldops.agents.reasoning.httpx.Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    monkeypatch.setattr("yieldops.agents.reasoning.time.sleep", delays.append)
    result = OpenAICompatibleReasoner("http://local/v1", "fixture").interpret(
        "profiler", {"count": 3}
    )
    assert result.evidence_keys == ["count"]
    assert len(attempts) == 3
    assert delays == [0.1, 0.2]


def test_narrative_does_not_retry_invalid_credentials(monkeypatch):
    attempts = []
    real_client = httpx.Client

    def handler(request):
        attempts.append(request)
        return httpx.Response(401)

    monkeypatch.setattr(
        "yieldops.agents.reasoning.httpx.Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    with pytest.raises(httpx.HTTPStatusError):
        OpenAICompatibleReasoner("http://local/v1", "fixture").interpret(
            "profiler", {"count": 3}
        )
    assert len(attempts) == 1
