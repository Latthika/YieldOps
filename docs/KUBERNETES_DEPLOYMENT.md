# Kubernetes deployment example

The optional manifests in `deploy/kubernetes/` describe one API replica, a private ClusterIP service, resource limits and health probes. The pod uses a non-root security context, read-only root filesystem and a temporary volume. The API image must be built and made available to the authorized cluster. PostgreSQL checkpoints are configured through the Secret. The example retains one replica until multi-pod operation and shared quotas are verified.

The deployment expects a Kubernetes Secret named `yieldops-runtime` with keys `api-keys-json` and `postgres-dsn`. Create it through your approved secret-management process. The DSN must point to a dedicated PostgreSQL database. Do not commit secret values. Replace the image reference with a verified registry digest before deployment.

Validate with `kubectl kustomize deploy/kubernetes`. On an authorized cluster, use `kubectl apply --dry-run=server -k deploy/kubernetes` to check server admission. Applying resources creates workloads and requires approval. No cluster deployment has been executed here.

The liveness probe checks process responsiveness. The readiness probe checks the telemetry PostgreSQL connection and schema when configured. External model and agent checkpoint readiness require separate checks. The manifest configures shared PostgreSQL rate limits. All replicas must use identical settings. The manifest configures shared PostgreSQL agent checkpoints and approval locks. TLS ingress, trusted proxy handling, network policies and secret rotation are production prerequisites.

See [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/) and [secret guidance](https://kubernetes.io/docs/concepts/configuration/secret/).

The example mounts `api-keys-json` as a read-only Secret file and supplies its path through `YIELDOPS_API_KEYS_JSON_FILE`. The API reads it at startup. Secret updates require a pod restart to apply. The PostgreSQL DSN is still supplied through Secret-backed environment variables. The manifest was rendered locally, with no cluster admission or deployment.

Readiness also checks configured shared rate-limit and agent checkpoint tables. A failed dependency returns HTTP 503 without connection details. Liveness remains a process-only check. These checks do not test external model availability or cluster networking.
