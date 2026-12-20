"""Opt-in OpenTelemetry tracing with a deliberately small attribute allowlist."""

from __future__ import annotations

import os
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from typing import Any

_active_tracing: ContextVar[Tracing | None] = ContextVar(
    "yieldops_tracing", default=None
)


def current_tracing() -> Tracing | None:
    return _active_tracing.get()


@contextmanager
def use_tracing(tracing: Tracing):
    token = _active_tracing.set(tracing)
    try:
        yield
    finally:
        _active_tracing.reset(token)


class Tracing:
    """Own a tracer provider without changing the process global provider."""

    def __init__(self, tracer: Any = None, provider: Any = None) -> None:
        self.tracer = tracer
        self.provider = provider

    @classmethod
    def from_environment(cls) -> Tracing:
        endpoint = os.environ.get("YIELDOPS_OTLP_TRACES_ENDPOINT", "").strip()
        if not endpoint:
            return cls()
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor
        except ImportError as exc:
            raise RuntimeError(
                "install the tracing extra to enable OTLP tracing"
            ) from exc
        provider = TracerProvider(
            resource=Resource.create({"service.name": "yieldops-api"})
        )
        provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint))
        )
        return cls(provider.get_tracer("yieldops"), provider)

    def span(self, name: str, *, context: Any = None, attributes: dict | None = None):
        if self.tracer is None:
            return nullcontext(None)
        return self.tracer.start_as_current_span(
            name,
            context=context,
            attributes=attributes,
            record_exception=False,
            set_status_on_exception=False,
        )

    def extract(self, headers: dict[str, str]):
        if self.tracer is None:
            return None
        from opentelemetry.trace.propagation.tracecontext import (
            TraceContextTextMapPropagator,
        )

        return TraceContextTextMapPropagator().extract(headers)

    def inject(self, headers: dict[str, str]) -> None:
        if self.tracer is not None:
            from opentelemetry.trace.propagation.tracecontext import (
                TraceContextTextMapPropagator,
            )

            TraceContextTextMapPropagator().inject(headers)

    def close(self) -> None:
        if self.provider is not None:
            self.provider.shutdown()


class TracingMiddleware:
    """Create request spans without capturing headers, paths, or bodies."""

    def __init__(self, app, tracing: Tracing) -> None:
        self.app = app
        self.tracing = tracing

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or self.tracing.tracer is None:
            await self.app(scope, receive, send)
            return
        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        context = self.tracing.extract(headers)
        with self.tracing.span(
            "HTTP request",
            context=context,
            attributes={"http.request.method": scope["method"]},
        ) as span:

            async def traced_send(message):
                if message["type"] == "http.response.start":
                    route = getattr(scope.get("route"), "path", None)
                    if route:
                        span.update_name(f"{scope['method']} {route}")
                        span.set_attribute("http.route", route)
                    span.set_attribute("http.response.status_code", message["status"])
                await send(message)

            await self.app(scope, receive, traced_send)
