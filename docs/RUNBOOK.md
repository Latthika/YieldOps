# Local Operations Runbook

## Start the API directly

```sh
uv run uvicorn yieldops.api.main:app --host 127.0.0.1 --port 8000
```

The default configuration uses the deterministic inference simulator and an in-memory telemetry store. Set `YIELDOPS_TELEMETRY_DB_PATH` to enable local SQLite telemetry persistence. Set `YIELDOPS_AGENT_CHECKPOINT_DB_PATH` to persist paused graph state and approval-token digests. Set `YIELDOPS_ENV=production` with a strong configured credential to require bearer authentication and disable interactive API documentation. Named role assignments are described in [Security](SECURITY.md).

Set `YIELDOPS_RATE_LIMIT_REQUESTS` and `YIELDOPS_RATE_LIMIT_WINDOW_SECONDS` to enable process-local per-peer fixed-window limiting. A zero request limit disables it. Compose uses 120 requests per 60 seconds unless overridden; HTTP 429 includes `Retry-After`. See [Security](SECURITY.md) before changing it.

## Start with Compose

On a host with Docker Engine and Compose installed:

```sh
docker compose config
docker compose up --build --detach
curl --fail http://127.0.0.1:8000/health
docker compose logs --tail=100 yieldops-api
docker compose down
```

The `yieldops-data` named volume stores the SQLite database and survives ordinary `docker compose down`. `docker compose down --volumes` deletes that data; use it only when intentionally discarding the local telemetry history. The image build and isolated smoke passed in v0.1 GitHub CI. The current development host lacks Docker.

## Read operational data

- `GET /health`: process responsiveness, public for health probes.
- `GET /v1/telemetry/summary`: counts, provenance, token totals, and latency percentiles.
- `GET /metrics`: process-local Prometheus text exposition. The optional `observability` Compose profile and provisioning files are described in [Deployment](DEPLOYMENT.md). CI validates the container and alert rules; full Compose networking remains unverified.
- `GET /v1/telemetry/profile`: aggregate workload shape.
- Each response includes `X-Request-ID`; the API emits a JSON log event with that ID and request timing metadata. Use it to locate the matching local log record. It is a request correlation value, not a distributed trace ID.

When authentication is configured, add `Authorization: Bearer <key>` to application route requests. Never paste the key into a public issue, command log, or repository.

## Data retention and recovery

SQLite keeps the most recent 10,000 telemetry rows. The prototype has manual backup and restore commands, but no automatic schedule or retention override. A local application-level restore drill passed. Before production use, define a backup cadence, verify off-host recovery, protect copies, and monitor free disk. Do not copy a live WAL database as a single file; use SQLite's supported backup API.

Create a consistent snapshot while the API is running:

```sh
uv run python scripts/backup_sqlite.py \
  --source /path/to/telemetry.sqlite3 \
  --destination /path/to/backups/telemetry-YYYY-MM-DD.sqlite3
```

Repeat for the configured agent checkpoint database. For Compose, create a snapshot inside the writable `/tmp` mount and copy it to the host:

```sh
docker compose exec -T yieldops-api python -c "from yieldops.storage.sqlite_backup import backup_sqlite_database; backup_sqlite_database('/var/lib/yieldops/telemetry.sqlite3', '/tmp/telemetry.sqlite3')"
docker compose cp yieldops-api:/tmp/telemetry.sqlite3 ./backups/telemetry.sqlite3
docker compose exec -T yieldops-api python -c "from yieldops.storage.sqlite_backup import backup_sqlite_database; backup_sqlite_database('/var/lib/yieldops/agents.sqlite3', '/tmp/agents.sqlite3')"
docker compose cp yieldops-api:/tmp/agents.sqlite3 ./backups/agents.sqlite3
```

The Compose backup commands have not been independently exercised in CI. Protect and copy the resulting files off-host. The restore helper below removes stale sidecars only after explicit stopped-service confirmation. The local application recovery drill exercises both databases across a process restart. Run it with `uv run --locked --extra agents python scripts/run_recovery_drill.py`. It uses temporary databases and synthetic inputs. The AWS staging smoke test verified telemetry persistence across an operator-run service restart. The container backup and restore procedure below remains unverified. [AWS validation](AWS_STAGING_VALIDATION.md)

The image includes a restore helper that requires an explicit stopped-service confirmation, validates a staged snapshot, and creates a rollback snapshot when replacing an existing database:

```sh
uv run python scripts/restore_sqlite.py \
  --backup /path/to/backups/telemetry.sqlite3 \
  --destination /path/to/telemetry.sqlite3 \
  --confirm-service-stopped --overwrite
```

For Compose, after copying a host backup into the named-volume staging path, run:

```sh
docker compose stop yieldops-api
docker compose cp ./backups/telemetry.sqlite3 yieldops-api:/var/lib/yieldops/restore-telemetry.sqlite3
docker compose run --rm --no-deps --entrypoint python yieldops-api /app/scripts/restore_sqlite.py --backup /var/lib/yieldops/restore-telemetry.sqlite3 --destination /var/lib/yieldops/telemetry.sqlite3 --confirm-service-stopped --overwrite
docker compose start yieldops-api
```

Repeat for the agent DB if required. The helper retains a pre-restore snapshot next to the destination. Verify the restored service and data before deleting staging/rollback files. These container steps remain unverified on this host.

## Troubleshooting

- Startup reports that production requires a credential: configure `YIELDOPS_API_KEY`, `YIELDOPS_API_KEYS_JSON`, or `YIELDOPS_METRICS_API_KEY` for the intended access.
- API returns 401: send the configured bearer key; `/health` does not require it.
- API returns 403: check the principal's role and, for approval, the reviewer name.
- Database `unable to open database file`: check `YIELDOPS_TELEMETRY_DB_PATH` parent directory ownership and write permission. In Compose, the named volume is mounted at `/var/lib/yieldops`.
- Agent route returns 503: install the optional `agents` extra. Agent state survives process restart only when `YIELDOPS_AGENT_CHECKPOINT_DB_PATH` points to a writable local SQLite file; otherwise it stays in memory.
