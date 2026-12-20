"""Shared sanitized inference failures."""

from yieldops.common.schemas import InferenceTelemetry


class InferenceBackendError(RuntimeError):
    """A failure with prompt free telemetry and an actionable category."""

    def __init__(self, telemetry: InferenceTelemetry) -> None:
        super().__init__("inference backend request failed")
        self.telemetry = telemetry
