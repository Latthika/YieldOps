# Local Container Deployment

## What the container setup does

`Dockerfile` builds the Python API in two stages. The builder installs the locked runtime dependencies; the final image copies only the virtual environment and application source. The runtime process runs as UID 10001 instead of root. Its image health check requests `/health`.

`compose.yaml` publishes the API only on host loopback at `127.0.0.1:8000`. It enables a read-only root filesystem, a small temporary filesystem, drops Linux capabilities, blocks privilege escalation, and caps the process count. Inference defaults to the simulator. SQLite telemetry and agent checkpoints use a named volume at `/var/lib/yieldops`; ordinary `docker compose down` retains it, while `docker compose down --volumes` deletes it. The image includes the backup/restore maintenance scripts. `.dockerignore` keeps virtual environments, caches, model weights, local environment files, and the learning archive out of the build context.

The v0.1 GitHub CI container job passed image build, isolated smoke and Prometheus rule tests. The authoring Mac lacks Docker. Full Compose networking and recovery still require separate verification. Historical local checks below describe that host.

## Run on a machine with Docker Engine and Compose

```sh
docker compose config
docker compose up --build --detach
curl --fail http://127.0.0.1:8000/health
docker compose ps
docker compose down
```

## Optional local metrics dashboard

The API remains the default Compose service. Enabling the `observability` profile also starts Prometheus and Grafana. Before starting it, put a metrics key and a separate Grafana admin password in the ignored local `.env` file. Never commit that file.

```sh
cp .env.example .env
openssl rand -hex 32
```

Run the generator twice. Copy one value to `YIELDOPS_METRICS_API_KEY` and the other to `GRAFANA_ADMIN_PASSWORD` in `.env`, then start the profile.

```sh
docker compose --profile observability up --build --detach
```

Open Grafana at `http://127.0.0.1:3000` and sign in as `admin` with the configured `GRAFANA_ADMIN_PASSWORD`. Prometheus is available at `http://127.0.0.1:9090`. Both host ports bind only to loopback. The dashboard is provisioned from `dashboards/yieldops-inference.json`; Prometheus scrapes the API's internal Compose service name every 15 seconds, authenticating with a Compose secret. Prometheus retains seven days of local samples in its named volume. The graph's counters and histograms are process-local, so API restarts reset them and multiple API replicas would produce incomplete per-process observations. The panels distinguish simulated and measured provenance where available and do not represent fleet-wide totals.

The scrape configuration uses Prometheus's documented scrape and bearer-authorization settings ([Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)). Compose secrets can source values from host environment variables and grant them only to selected services ([Docker Compose secrets](https://docs.docker.com/reference/compose-file/secrets/)). Grafana loads the dashboard and data source from provisioning files ([Grafana provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/)); its Docker image supports loading the admin password from a secret file ([Grafana Docker configuration](https://grafana.com/docs/grafana/latest/setup-grafana/configure-docker/)).

Native Prometheus 3.17.0 verified an authenticated local scrape and all three dashboard queries using a temporary config with local addresses. Native Grafana 13.4.0 verified provisioning, queries and browser rendering with synthetic traffic. Compose containers and networking remain unverified because Docker is unavailable.

The API uses bounded SQLite telemetry and a durable SQLite agent checkpointer in this Compose configuration. LangGraph's SQLite saver and the one-time token digest table share the named data volume. The image installs the `agents` extra. This preserves paused reviews after a single-container restart, but the volume is local and is not suitable for multiple replicas or a remote database topology.

## Current validation and limits

The host used for this implementation has no `docker` executable or Docker daemon. The Compose YAML is parsed locally, the Dockerfile and ignore list are inspected, and the application test suite is run outside a container. **No image build, container health check, or Compose startup has been executed.** Verify those commands on a Docker-enabled machine before relying on the image.

This is a local deployment template, not a production release. There is no external authentication, TLS termination, off-host backup, secret manager, image vulnerability scan, registry workflow, or orchestration deployment. Do not expose the API beyond loopback until access control and deployment security are implemented.

Design follows Docker's [multi-stage build guidance](https://docs.docker.com/build/building/multi-stage/), [build best practices](https://docs.docker.com/build/building/best-practices/), and [Compose health-check startup behavior](https://docs.docker.com/compose/how-tos/startup-order/).

SQLite's WAL mode allows readers alongside a writer but serializes writers and requires same-host processes; see the [SQLite WAL documentation](https://www.sqlite.org/wal.html). Python's `sqlite3` lock timeout behavior is documented in the [Python 3.12 library reference](https://docs.python.org/3.12/library/sqlite3.html).

## Learning concepts

- A **multi-stage build** keeps build-time tools out of the runtime image.
- A **non-root user** reduces privileges available to the process.
- A **read-only filesystem** makes unexpected writes fail; `/tmp` is explicitly temporary and size-limited.
- A **health check** observes application responsiveness. It does not prove model correctness, data durability, or external dependencies.
- A Compose **port binding** of `127.0.0.1` keeps this demo reachable only from the host by default.

## Optional local trace viewer

The `compose.tracing.yaml` overlay configures the API to export OTLP HTTP spans to Jaeger. Start it with the command below.

```sh
docker compose -f compose.yaml -f compose.tracing.yaml up --build --detach
```

Send an inference request to the API and open `http://127.0.0.1:16686`. Select the `yieldops-api` service and look for the request and inference spans. The explicit `monitoring/jaeger.yaml` configuration uses bounded transient memory. Its OTLP receiver is reachable on the Compose network and its UI is bound to host loopback. Native Jaeger 2.23.0 validated the config and returned the expected spans from a temporary API. The container image and Compose networking remain unverified because Docker is unavailable. The [Jaeger guide](https://www.jaegertracing.io/docs/2.23/getting-started/) describes the all-in-one image and ports.

Native Grafana 13.4.0 rendered all three dashboard panels in headless Chrome with sustained synthetic traffic. Prometheus and Grafana queries returned data. The screenshot is `docs/grafana_dashboard.png` from the workspace root. Compose networking remains unverified.


## Container acceptance in CI

The container CI job validates Compose, builds the runtime image, and runs `bash scripts/smoke_container.sh yieldops:ci`. The script starts an isolated read-only container without publishing ports or mounting persistent volumes. It checks readiness, non-root execution, simulated inference and telemetry, then removes only the container it started. The image remains available to inspect.

Local tests exercise cleanup paths using a Docker substitute. Actual image build and runtime verification require a Docker-enabled host or a successful CI run. Neither has been performed in this workspace.

The [uv Docker guide](https://docs.astral.sh/uv/guides/integration/docker/) documents the multi-stage installation pattern. Docker documents the runtime options in its [container run reference](https://docs.docker.com/reference/cli/docker/container/run/).
## Example alert rules

The observability profile loads `monitoring/yieldops-alerts.yml`. It checks target availability, sustained failure ratio and measured P95 latency. Thresholds are examples that require agreement before production use. Prometheus evaluates the rules; no Alertmanager or notification destination is configured.

Run `promtool check rules monitoring/yieldops-alerts.yml` and `promtool test rules monitoring/tests/yieldops-alerts.test.yml` with Prometheus tooling installed. The tests use synthetic time series.
