"""FastAPI application entry point."""

import asyncio
import json
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError

from yieldops.agents.schemas import (
    OptimizationApprovalRequest,
    OptimizationApprovalResponse,
    OptimizationAssessmentRequest,
    OptimizationAssessmentResponse,
)
from yieldops.api.rate_limit import RateLimitMiddleware, load_rate_limit
from yieldops.api.request_logging import (
    RequestLoggingMiddleware,
    configure_request_logger,
)
from yieldops.api.security import (
    APIAccessPolicy,
    APIPrincipal,
    bearer_scheme,
    load_api_access,
    verify_bearer_key,
)
from yieldops.api.shared_rate_limit import PostgresRateLimitStore
from yieldops.common.schemas import (
    AnomalyRecord,
    CostEstimate,
    CostRateCard,
    InferenceRequest,
    InferenceResponse,
    TelemetrySummary,
    WorkloadProfile,
)
from yieldops.cost.attribution import estimate_token_cost
from yieldops.cost.infrastructure import (
    InfrastructureCostStudy,
    estimate_infrastructure_cost,
)
from yieldops.evaluation.anomaly import detect_high_latency
from yieldops.forecasting.capacity import CapacityScenario, estimate_capacity
from yieldops.inference.anthropic import AnthropicBackend
from yieldops.inference.backend import InferenceBackend
from yieldops.inference.errors import InferenceBackendError
from yieldops.inference.openai_compatible import OpenAICompatibleBackend
from yieldops.inference.simulator import SimulatedInferenceBackend
from yieldops.telemetry.postgres import PostgresTelemetryStore
from yieldops.telemetry.prometheus import PrometheusMetrics
from yieldops.telemetry.store import (
    InMemoryTelemetryStore,
    SQLiteTelemetryStore,
    _summarize,
)
from yieldops.telemetry.tracing import Tracing, TracingMiddleware, use_tracing
from yieldops.workload.profiling import profile_telemetry

api_environment = os.environ.get("YIELDOPS_ENV", "development").strip().lower()
api_access: APIAccessPolicy = load_api_access(os.environ)
tracing = Tracing.from_environment()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.environ.get("YIELDOPS_AGENT_POSTGRES_DSN", "").strip():
        # Fail startup when explicitly configured checkpoint storage is unavailable.
        await asyncio.to_thread(_initialize_shared_agents)
    yield
    if isinstance(inference_backend, AnthropicBackend):
        await asyncio.to_thread(inference_backend.close)
    await asyncio.to_thread(tracing.close)


def _initialize_shared_agents() -> None:
    from yieldops.agents.service import agent_workflow_service

    if agent_workflow_service is None:
        raise RuntimeError("shared agent checkpoint initialization failed")


app = FastAPI(
    title="YieldOps",
    description="Inference operations and optimization platform",
    version="0.4.1",
    lifespan=lifespan,
    docs_url=None if api_environment == "production" else "/docs",
    redoc_url=None if api_environment == "production" else "/redoc",
    openapi_url=None if api_environment == "production" else "/openapi.json",
)
rate_limit, rate_limit_window = load_rate_limit(dict(os.environ))
rate_limit_dsn = os.environ.get("YIELDOPS_RATE_LIMIT_POSTGRES_DSN", "").strip()
if rate_limit_dsn and not rate_limit:
    raise ValueError("shared rate limiting requires a positive request limit")
rate_limit_store = PostgresRateLimitStore(rate_limit_dsn) if rate_limit_dsn else None
app.add_middleware(
    RateLimitMiddleware,
    limit=rate_limit,
    window_seconds=rate_limit_window,
    store=rate_limit_store,
)
app.add_middleware(RequestLoggingMiddleware, logger=configure_request_logger())
app.add_middleware(TracingMiddleware, tracing=tracing)


def require_role(required_role: str):
    """Create a dependency that requires an authenticated caller role."""

    async def check_role(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    ) -> APIPrincipal | None:
        return verify_bearer_key(request, credentials, api_access, required_role)

    return check_role


def _configured_backend() -> InferenceBackend:
    backend_type = os.environ.get("YIELDOPS_INFERENCE_BACKEND", "simulated")
    if backend_type == "simulated":
        return SimulatedInferenceBackend()
    if backend_type == "anthropic":
        return AnthropicBackend.from_environment()
    if backend_type == "openai_compatible":
        return OpenAICompatibleBackend.from_environment(tracing=tracing)
    raise ValueError(f"Unsupported YIELDOPS_INFERENCE_BACKEND: {backend_type}")


def _configured_telemetry_store() -> (
    InMemoryTelemetryStore | SQLiteTelemetryStore | PostgresTelemetryStore
):
    dsn = os.environ.get("YIELDOPS_POSTGRES_DSN", "").strip()
    database_path = os.environ.get("YIELDOPS_TELEMETRY_DB_PATH", "").strip()
    if dsn and database_path:
        raise ValueError("configure only one telemetry database")
    if dsn:
        return PostgresTelemetryStore(dsn)
    if database_path:
        return SQLiteTelemetryStore(database_path)
    return InMemoryTelemetryStore()


inference_backend: InferenceBackend = _configured_backend()
telemetry_store = _configured_telemetry_store()
prometheus_metrics = PrometheusMetrics()


@app.get("/health", tags=["operations"])
async def health_check() -> dict[str, str]:
    """Report whether the API process is responsive."""
    return {"status": "ok"}


@app.get("/ready", tags=["operations"])
async def readiness_check() -> dict[str, str]:
    """Check configured shared dependencies before accepting traffic."""
    try:
        if isinstance(telemetry_store, PostgresTelemetryStore):
            if not await asyncio.to_thread(telemetry_store.ready):
                raise RuntimeError("telemetry storage unavailable")
        if rate_limit_store and not await asyncio.to_thread(rate_limit_store.ready):
            raise RuntimeError("rate limit storage unavailable")
        if os.environ.get("YIELDOPS_AGENT_POSTGRES_DSN", "").strip():
            from yieldops.agents.service import agent_workflow_service

            if not await asyncio.to_thread(agent_workflow_service.ready):
                raise RuntimeError("agent storage unavailable")
    except Exception:
        raise HTTPException(status_code=503, detail="dependency unavailable") from None
    return {"status": "ready"}


@app.post(
    "/v1/inference",
    response_model=InferenceResponse,
    tags=["inference"],
    dependencies=[Depends(require_role("inference"))],
)
async def run_inference(request: InferenceRequest) -> InferenceResponse:
    """Run a backend without blocking the event loop; store metadata only."""
    with tracing.span(
        "inference", attributes={"yieldops.backend": inference_backend.name}
    ) as span:
        try:
            response = await asyncio.to_thread(inference_backend.infer, request)
        except InferenceBackendError as exc:
            if span is not None:
                span.set_attribute("yieldops.outcome", "failure")
            await asyncio.to_thread(telemetry_store.add, exc.telemetry)
            prometheus_metrics.record(exc.telemetry)
            raise HTTPException(
                status_code=429
                if exc.telemetry.error_type in {"spending_limit", "rate_limited"}
                else 502,
                detail={
                    "error": exc.telemetry.error_type,
                    "request_id": str(exc.telemetry.request_id),
                }
                if isinstance(inference_backend, AnthropicBackend)
                else "inference backend request failed",
            ) from None
        if span is not None:
            span.set_attribute("yieldops.outcome", "success")
    await asyncio.to_thread(telemetry_store.add, response.telemetry)
    prometheus_metrics.record(response.telemetry)
    return response


@app.post(
    "/v1/inference/stream",
    tags=["inference"],
    dependencies=[Depends(require_role("inference"))],
)
def stream_inference(request: InferenceRequest) -> StreamingResponse:
    """Stream Claude text as SSE, followed by telemetry or a sanitized error."""
    if not isinstance(inference_backend, AnthropicBackend):
        raise HTTPException(
            status_code=409, detail="streaming requires the Anthropic backend"
        )

    def events():
        generator = inference_backend.generate(request, stream=True)
        try:
            for item in generator:
                if isinstance(item, InferenceResponse):
                    telemetry_store.add(item.telemetry)
                    prometheus_metrics.record(item.telemetry)
                    payload = {
                        "type": "complete",
                        "telemetry": item.telemetry.model_dump(mode="json"),
                    }
                else:
                    payload = {"type": "text", "text": item}
                yield "data: " + json.dumps(payload) + "\n\n"
        except InferenceBackendError as exc:
            telemetry_store.add(exc.telemetry)
            prometheus_metrics.record(exc.telemetry)
            yield (
                "data: "
                + json.dumps(
                    {
                        "type": "error",
                        "error": exc.telemetry.error_type,
                        "request_id": str(exc.telemetry.request_id),
                    }
                )
                + "\n\n"
            )
        finally:
            generator.close()

    return StreamingResponse(
        events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@app.get(
    "/v1/telemetry/summary",
    response_model=TelemetrySummary,
    tags=["telemetry"],
    dependencies=[Depends(require_role("telemetry"))],
)
async def get_telemetry_summary(
    experiment_id: str | None = Query(default=None, max_length=128),
) -> TelemetrySummary:
    """Summarize retained request metrics with provenance counts."""
    if experiment_id is None:
        return await asyncio.to_thread(telemetry_store.summary)
    records = await asyncio.to_thread(telemetry_store.snapshot)
    return _summarize(tuple(r for r in records if r.experiment_id == experiment_id))


@app.get(
    "/metrics", include_in_schema=False, dependencies=[Depends(require_role("metrics"))]
)
async def get_prometheus_metrics() -> Response:
    """Export API-process metrics in Prometheus text format."""
    return Response(
        content=prometheus_metrics.render(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@app.get(
    "/v1/telemetry/profile",
    response_model=WorkloadProfile,
    tags=["telemetry"],
    dependencies=[Depends(require_role("telemetry"))],
)
async def get_workload_profile(
    experiment_id: str | None = Query(default=None, max_length=128),
) -> WorkloadProfile:
    """Profile retained requests by model and task category."""
    records = await asyncio.to_thread(telemetry_store.snapshot)
    return profile_telemetry(
        r for r in records if experiment_id is None or r.experiment_id == experiment_id
    )


@app.get(
    "/v1/telemetry/anomalies",
    response_model=list[AnomalyRecord],
    tags=["telemetry"],
    dependencies=[Depends(require_role("telemetry"))],
)
async def get_latency_anomalies(
    window_size: int = Query(default=20, ge=3, le=500),
    threshold: float = Query(default=3.5, gt=0),
) -> list[AnomalyRecord]:
    """Apply the rolling median/MAD baseline to the retained sample."""
    records = await asyncio.to_thread(telemetry_store.snapshot)
    return detect_high_latency(records, window_size=window_size, threshold=threshold)


@app.post(
    "/v1/telemetry/cost-estimate",
    response_model=CostEstimate,
    tags=["telemetry"],
    dependencies=[Depends(require_role("telemetry"))],
)
async def get_cost_estimate(rate_card: CostRateCard) -> CostEstimate:
    """Estimate token charges from caller-supplied rates and retained telemetry."""
    records = await asyncio.to_thread(telemetry_store.snapshot)
    return estimate_token_cost(records, rate_card)


@app.post(
    "/v1/telemetry/infrastructure-cost-estimate",
    tags=["telemetry"],
    dependencies=[Depends(require_role("telemetry"))],
)
async def get_infrastructure_cost_estimate(
    study: InfrastructureCostStudy,
) -> dict[str, object]:
    """Estimate allocation using explicitly supplied GPU billing intervals."""
    return estimate_infrastructure_cost(study)


@app.post(
    "/v1/forecast/capacity-estimate",
    tags=["forecasting"],
    dependencies=[Depends(require_role("telemetry"))],
)
async def get_capacity_estimate(scenario: CapacityScenario) -> dict[str, object]:
    """Estimate backlog and GPU requirements from supplied demand and service rates."""
    return estimate_capacity(scenario)


@app.post(
    "/v1/agents/optimization/assess",
    response_model=OptimizationAssessmentResponse,
    tags=["agents"],
    dependencies=[Depends(require_role("optimizer"))],
)
async def assess_optimization(
    request: OptimizationAssessmentRequest,
) -> dict[str, object]:
    """Assess supplied candidate evidence and pause for human approval."""
    try:
        from yieldops.agents.service import agent_workflow_service
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="Agent workflow support is optional; install YieldOps with the agents extra.",
        ) from exc
    try:
        with use_tracing(tracing):
            return await asyncio.to_thread(
                agent_workflow_service.start,
                telemetry_records=[
                    item.model_dump(mode="json")
                    for item in await asyncio.to_thread(telemetry_store.snapshot)
                ],
                infrastructure=request.infrastructure,
                candidates=request.candidates,
                constraints=request.constraints,
                objective=request.objective,
                benchmark_tool=request.benchmark_tool,
                task_comparison=request.task_comparison,
                diagnostic_series=request.diagnostic_series,
                simulator_benchmark=request.simulator_benchmark,
                simulated_comparison=request.simulated_comparison,
                local_benchmark=request.local_benchmark,
            )
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@app.post(
    "/v1/agents/optimization/{thread_id}/approval",
    response_model=OptimizationApprovalResponse,
    tags=["agents"],
)
async def submit_optimization_approval(
    thread_id: str,
    request: OptimizationApprovalRequest,
    principal: APIPrincipal | None = Depends(require_role("reviewer")),
) -> dict[str, object]:
    """Record a human decision; approval authorizes no automatic execution."""
    if principal is not None and not api_access.allow_anonymous:
        if request.decision.reviewer != principal.subject:
            raise HTTPException(
                status_code=403, detail="reviewer must match authenticated caller"
            )
    try:
        from yieldops.agents.service import agent_workflow_service
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="Agent workflow support is optional; install YieldOps with the agents extra.",
        ) from exc
    with use_tracing(tracing):
        result = await asyncio.to_thread(
            agent_workflow_service.approve,
            thread_id,
            request.approval_token,
            request.decision,
        )
    if result is None:
        raise HTTPException(
            status_code=404, detail="approval thread or token is invalid"
        )
    return result
