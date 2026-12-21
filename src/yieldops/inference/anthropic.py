"""Native Claude Messages transport with bounded spending and sanitized failures."""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from threading import Lock
from uuid import uuid4

import httpx

from yieldops.common.schemas import (
    InferenceRequest,
    InferenceResponse,
    InferenceTelemetry,
    MetricProvenance,
)
from yieldops.inference.errors import InferenceBackendError

PRICING_SOURCE = "https://platform.claude.com/docs/en/models/haiku-4-5/overview"


@dataclass(frozen=True)
class ModelPrice:
    input_per_million: float
    output_per_million: float
    source: str


# Standard first-party text pricing, reviewed 2026-12-20.
PRICES = {
    "claude-haiku-4-5-20251001": ModelPrice(1.0, 5.0, PRICING_SOURCE),
    "claude-sonnet-4-6": ModelPrice(
        3.0, 15.0, "https://platform.claude.com/docs/en/models/sonnet-4-6/overview"
    ),
}


class SpendingLimit:
    """Reserve an upper estimate before each call, including concurrent calls."""

    def __init__(self, cap_usd: float) -> None:
        if not 0 < cap_usd < float("inf"):
            raise ValueError("spending cap must be positive and finite")
        self.cap = cap_usd
        self._used = 0.0
        self._lock = Lock()

    def reserve(self, amount: float) -> bool:
        with self._lock:
            if self._used + amount > self.cap:
                return False
            self._used += amount
            return True

    def settle(self, reserved: float, actual: float) -> None:
        with self._lock:
            self._used += actual - reserved


class ProviderFailure(Exception):
    def __init__(self, category: str) -> None:
        self.category = category


def _count(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ProviderFailure("malformed_response")
    return value


class AnthropicBackend:
    """First party Messages API. Streaming yields text and a final response."""

    name = "anthropic"

    def __init__(
        self,
        api_key: str,
        model: str,
        cap_usd: float,
        *,
        timeout_seconds: float = 30,
        max_retries: int = 1,
        client: httpx.Client | None = None,
    ) -> None:
        if not api_key.strip() or model not in PRICES:
            raise ValueError("Anthropic key and a priced model are required")
        if not 0 < timeout_seconds <= 300 or not 0 <= max_retries <= 2:
            raise ValueError("invalid Anthropic timeout or retry limit")
        self.model = model
        self.price = PRICES[model]
        self.budget = SpendingLimit(cap_usd)
        self._key = api_key
        self._timeout = timeout_seconds
        self._retries = max_retries
        self._client = client or httpx.Client(timeout=timeout_seconds, trust_env=False)
        self._owns_client = client is None

    @classmethod
    def from_environment(cls) -> AnthropicBackend:
        try:
            return cls(
                os.environ.get("ANTHROPIC_API_KEY", ""),
                os.environ.get("YIELDOPS_ANTHROPIC_MODEL", ""),
                float(os.environ["YIELDOPS_ANTHROPIC_SPEND_CAP_USD"]),
                timeout_seconds=float(
                    os.environ.get("YIELDOPS_ANTHROPIC_TIMEOUT_SECONDS", "30")
                ),
                max_retries=int(os.environ.get("YIELDOPS_ANTHROPIC_MAX_RETRIES", "1")),
            )
        except (KeyError, ValueError):
            raise ValueError(
                "configure Anthropic key, priced model, positive spend cap and valid limits"
            ) from None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def infer(self, request: InferenceRequest) -> InferenceResponse:
        for item in self.generate(request, stream=request.stream):
            if isinstance(item, InferenceResponse):
                return item
        raise RuntimeError("missing inference result")

    def generate(
        self,
        request: InferenceRequest,
        *,
        stream: bool = True,
        output_schema: dict | None = None,
    ) -> Iterator[str | InferenceResponse]:
        request_id = uuid4()
        started = time.perf_counter()
        first = None
        chunks: list[str] = []
        model = self.model
        input_tokens = output_tokens = None
        stop_reason = None
        block_types: list[str] = []
        reserved = 0.0
        price = self.price

        def telemetry(success: bool, error: str | None = None) -> InferenceTelemetry:
            elapsed = (time.perf_counter() - started) * 1000
            ttft = (first - started) * 1000 if first is not None else None
            cost = (
                (
                    input_tokens * price.input_per_million
                    + output_tokens * price.output_per_million
                )
                / 1_000_000
                if input_tokens is not None and output_tokens is not None
                else None
            )
            return InferenceTelemetry(
                request_id=request_id,
                timestamp_utc=datetime.now(timezone.utc),
                model_name=model,
                tenant_id=request.tenant_id,
                task_category=request.task_category,
                experiment_id=request.experiment_id,
                provider="anthropic",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                token_count_provenance=MetricProvenance.MEASURED
                if cost is not None
                else None,
                ttft_ms=ttft,
                end_to_end_latency_ms=elapsed,
                tpot_ms=max(elapsed - ttft, 0) / (output_tokens - 1)
                if ttft is not None and output_tokens and output_tokens > 1
                else None,
                output_tokens_per_second=output_tokens * 1000 / elapsed
                if output_tokens is not None and elapsed
                else None,
                estimated_cost_usd=cost,
                pricing_source=price.source,
                stop_reason=stop_reason,
                content_block_types=block_types,
                success=success,
                provenance=MetricProvenance.MEASURED,
                error_type=error,
            )

        try:
            if request.model_name not in {self.model, "yieldops-simulator"}:
                raise ProviderFailure("model_not_allowed")
            # UTF-8 bytes conservatively bound text tokens; allow additional message framing.
            ceiling = (
                (
                    len(request.prompt.encode())
                    + len(json.dumps(output_schema or {}).encode())
                    + 1024
                )
                * price.input_per_million
                + request.max_output_tokens * price.output_per_million
            ) / 1_000_000
            payload = {
                "model": model,
                "max_tokens": request.max_output_tokens,
                "messages": [{"role": "user", "content": request.prompt}],
                "temperature": request.temperature,
                "stream": stream,
            }
            if output_schema is not None:
                payload["output_config"] = {
                    "format": {"type": "json_schema", "schema": output_schema}
                }
            if request.top_p != 1.0:
                raise ProviderFailure("unsupported_sampling")
            headers = {"x-api-key": self._key, "anthropic-version": "2023-06-01"}
            for attempt in range(self._retries + 1):
                if not self.budget.reserve(ceiling):
                    raise ProviderFailure("spending_limit")
                reserved = ceiling
                try:
                    with self._client.stream(
                        "POST",
                        "https://api.anthropic.com/v1/messages",
                        headers=headers,
                        json=payload,
                        timeout=self._timeout,
                    ) as response:
                        status = response.status_code
                        if status == 429:
                            self.budget.settle(reserved, 0)
                            reserved = 0
                            if attempt < self._retries:
                                time.sleep(min(0.25 * (attempt + 1), 1))
                                continue
                            raise ProviderFailure("rate_limited")
                        if status in (401, 403):
                            self.budget.settle(reserved, 0)
                            reserved = 0
                            raise ProviderFailure("authentication")
                        if status >= 400:
                            raise ProviderFailure(
                                "provider_unavailable"
                                if status >= 500
                                else "invalid_request"
                            )
                        if stream:
                            complete = False
                            for line in response.iter_lines():
                                if time.perf_counter() - started > self._timeout:
                                    raise ProviderFailure("timeout")
                                if not line.startswith("data:"):
                                    continue
                                event = json.loads(line[5:].strip())
                                kind = event.get("type")
                                if kind == "error":
                                    raise ProviderFailure("provider_stream_error")
                                if kind == "message_start":
                                    message = event["message"]
                                    if message.get("model") != self.model:
                                        raise ProviderFailure("model_mismatch")
                                    model = message["model"]
                                    usage = message.get("usage") or {}
                                    input_tokens = _count(usage.get("input_tokens"))
                                    if usage.get(
                                        "cache_read_input_tokens", 0
                                    ) or usage.get("cache_creation_input_tokens", 0):
                                        raise ProviderFailure(
                                            "unsupported_cached_usage"
                                        )
                                elif kind == "content_block_start":
                                    block_type = (event.get("content_block") or {}).get(
                                        "type"
                                    )
                                    if isinstance(block_type, str):
                                        block_types.append(
                                            block_type
                                            if block_type
                                            in {
                                                "text",
                                                "thinking",
                                                "redacted_thinking",
                                                "tool_use",
                                            }
                                            else "other"
                                        )
                                elif kind == "content_block_delta":
                                    delta = event.get("delta") or {}
                                    if delta.get("type") == "text_delta" and delta.get(
                                        "text"
                                    ):
                                        part = delta["text"]
                                        if not isinstance(part, str):
                                            raise ProviderFailure("malformed_response")
                                        if first is None:
                                            first = time.perf_counter()
                                        chunks.append(part)
                                        yield part
                                elif kind == "message_delta":
                                    usage = event.get("usage") or {}
                                    if "output_tokens" in usage:
                                        output_tokens = _count(usage["output_tokens"])
                                    reason = (event.get("delta") or {}).get(
                                        "stop_reason"
                                    )
                                    if reason is not None:
                                        if reason not in (
                                            "end_turn",
                                            "stop_sequence",
                                            "max_tokens",
                                        ):
                                            raise ProviderFailure("unsupported_stop")
                                        stop_reason = reason
                                elif kind == "message_stop":
                                    complete = True
                                    break
                            if not complete:
                                raise ProviderFailure("truncated_stream")
                        else:
                            response.read()
                            message = response.json()
                            if message.get("model") != self.model:
                                raise ProviderFailure("model_mismatch")
                            model = message["model"]
                            usage = message["usage"]
                            input_tokens = _count(usage.get("input_tokens"))
                            output_tokens = _count(usage.get("output_tokens"))
                            if usage.get("cache_read_input_tokens", 0) or usage.get(
                                "cache_creation_input_tokens", 0
                            ):
                                raise ProviderFailure("unsupported_cached_usage")
                            reason = message.get("stop_reason")
                            if reason not in (
                                "end_turn",
                                "stop_sequence",
                                "max_tokens",
                            ):
                                raise ProviderFailure("unsupported_stop")
                            stop_reason = reason
                            for block in message["content"]:
                                block_type = block.get("type")
                                block_types.append(
                                    block_type
                                    if block_type
                                    in {
                                        "text",
                                        "thinking",
                                        "redacted_thinking",
                                        "tool_use",
                                    }
                                    else "other"
                                )
                                if block.get("type") == "text":
                                    if not isinstance(block.get("text"), str):
                                        raise ProviderFailure("malformed_response")
                                    chunks.append(block["text"])
                        if time.perf_counter() - started > self._timeout:
                            raise ProviderFailure("timeout")
                        if input_tokens is None or output_tokens is None or not chunks:
                            raise ProviderFailure("malformed_response")
                        if stop_reason == "max_tokens":
                            actual = (
                                input_tokens * price.input_per_million
                                + output_tokens * price.output_per_million
                            ) / 1_000_000
                            self.budget.settle(reserved, actual)
                            raise ProviderFailure("output_truncated")
                        if stop_reason not in ("end_turn", "stop_sequence"):
                            raise ProviderFailure("unsupported_stop")
                        actual = (
                            input_tokens * price.input_per_million
                            + output_tokens * price.output_per_million
                        ) / 1_000_000
                        self.budget.settle(reserved, actual)
                        yield InferenceResponse(
                            request_id=request_id,
                            model_name=model,
                            output="".join(chunks),
                            telemetry=telemetry(True),
                        )
                        return
                except httpx.TimeoutException:
                    raise ProviderFailure("timeout") from None
                except httpx.HTTPError:
                    raise ProviderFailure("connection") from None
            raise ProviderFailure("provider_unavailable")
        except (ValueError, KeyError, TypeError, AttributeError):
            raise InferenceBackendError(
                telemetry(False, "malformed_response")
            ) from None
        except ProviderFailure as exc:
            raise InferenceBackendError(telemetry(False, exc.category)) from None
