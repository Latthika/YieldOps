# Deployment

## Local container

Build and start the API with `docker compose up --build --detach`. Check `docker compose ps` and `http://127.0.0.1:8000/health`. Stop it with `docker compose down`. The named data volume persists unless explicitly removed.

The image runs as a non-root user. Compose binds the API to loopback and uses a read-only root filesystem. The default inference backend is simulated. Configure credentials through environment variables or mounted files as described in [security](SECURITY.md).

## Observability

Set `YIELDOPS_METRICS_API_KEY` and `GRAFANA_ADMIN_PASSWORD` securely before running `docker compose --profile observability up --build --detach`. Prometheus scrapes authenticated metrics and Grafana provisions dashboards. Do not commit the values. Compose secrets and local environment files require host access controls.

## Kubernetes example

The manifests in `deploy/kubernetes` provide a single-replica example. Supply a verified image and the `yieldops-runtime` secret with `api-keys-json` and `postgres-dsn` keys through an approved secret manager. Render with `kubectl kustomize deploy/kubernetes` before any authorized deployment. Cluster deployment and multi-host failover remain unverified.

## AWS staging

The single-host staging deployment passed its acceptance checks. The operator completed teardown manually after an automatic cleanup failure. See the [validation report](AWS_STAGING_VALIDATION.md) and [Terraform staging guide](AWS_STAGING.md).

## Validation scope

GitHub CI builds the container, runs isolated smoke tests and checks Prometheus rules. Full production identity, cluster admission, failover and operational billing remain outside the verified scope. See the [runbook](RUNBOOK.md) for recovery procedures.
