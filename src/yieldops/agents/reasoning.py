"""Optional structured LLM interpretation for agent narratives only.

The LLM never calculates candidate scores or controls policy decisions. Its inputs
are aggregated, prompt-free metrics and its output is treated as untrusted prose.
"""

from __future__ import annotations

import json
import os
import time
from typing import Protocol

import httpx
from pydantic import BaseModel, ConfigDict, Field


class Narrative(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=1200)
    evidence_keys: list[str] = Field(max_length=8)


class AgentReasoner(Protocol):
    """Small provider boundary for text interpretation, not numeric decisions."""

    def interpret(self, role: str, evidence: dict[str, object]) -> Narrative: ...


class OpenAICompatibleReasoner:
    """Call a configured compatible chat endpoint for a bounded JSON narrative."""

    def __init__(
        self,
        base_url: str,
        model_name: str,
        *,
        api_key: str | None = None,
        timeout_seconds: float = 30,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    @classmethod
    def from_environment(cls) -> "OpenAICompatibleReasoner | None":
        base_url = os.environ.get("YIELDOPS_AGENT_MODEL_BASE_URL")
        if not base_url:
            return None
        return cls(
            base_url,
            os.environ.get("YIELDOPS_AGENT_MODEL_NAME", "yieldops-agent-model"),
            api_key=os.environ.get("YIELDOPS_AGENT_MODEL_API_KEY"),
        )

    def interpret(self, role: str, evidence: dict[str, object]) -> Narrative:
        allowed_keys = sorted(evidence)
        body = {
            "model": self.model_name,
            "temperature": 0,
            "max_tokens": 256,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Interpret only the supplied aggregate evidence. Do not invent measurements, "
                        "causes, costs, or recommendations. Return a JSON object with exactly "
                        "summary (string) and evidence_keys (array of supplied keys)."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "role": role,
                            "evidence": evidence,
                            "allowed_keys": allowed_keys,
                        },
                        sort_keys=True,
                    ),
                },
            ],
        }
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        with httpx.Client(timeout=self.timeout_seconds) as client:
            for attempt in range(3):
                try:
                    response = client.post(
                        f"{self.base_url}/chat/completions", json=body, headers=headers
                    )
                    response.raise_for_status()
                    break
                except (httpx.TimeoutException, httpx.NetworkError):
                    if attempt == 2:
                        raise
                except httpx.HTTPStatusError as exc:
                    if (
                        exc.response.status_code not in {429, 502, 503, 504}
                        or attempt == 2
                    ):
                        raise
                time.sleep(0.1 * (2**attempt))
        content = response.json()["choices"][0]["message"]["content"]
        narrative = Narrative.model_validate_json(content)
        if not set(narrative.evidence_keys).issubset(allowed_keys):
            raise ValueError("agent model cited an evidence key that was not supplied")
        return narrative
