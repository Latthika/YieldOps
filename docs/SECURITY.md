# Security Notes

## Current controls

- Production mode requires at least one configured credential. Tokens must contain at least 32 UTF-8 bytes with no surrounding whitespace.
- Named principals in `YIELDOPS_API_KEYS_JSON` receive roles for inference, telemetry, metrics, optimization assessment, or review. The legacy `YIELDOPS_API_KEY` grants all roles to `legacy-admin`. `YIELDOPS_METRICS_API_KEY` grants metrics access only. `/health` remains public.
- Token digests are compared with `hmac.compare_digest`. Missing and incorrect keys receive 401. Authenticated callers without the required role receive 403. Approval reviewer names must match the authenticated subject.
- Swagger, ReDoc, and the OpenAPI schema endpoint are disabled when `YIELDOPS_ENV=production`.
- Inference telemetry records operational metadata only; prompts and generated text are not part of the persisted schema. The API binds to loopback in the local Compose configuration.
- Structured HTTP logs contain a generated request ID, method, path, status, timestamp, duration, and authenticated subject when available. Request bodies, query strings, headers, prompts, completions, and bearer keys are excluded.
- Optional fixed-window request limiting can return HTTP 429 with `Retry-After`. Local development defaults to disabled; Compose configures a starter per-address limit. This is process-local and does not provide distributed or identity-based quotas.
- When SQLite agent persistence is enabled, the local database contains benchmark/evidence workflow state, a SHA-256 digest plus expiry for an approval token, and the reviewer decision/result needed for idempotent retry; it does not store the raw token. Application-level encryption at rest is not configured, so filesystem and volume access must be restricted.
- Durable approvals use a per-thread POSIX advisory file lock to avoid concurrent local processes resuming the same workflow checkpoint. A spawned-process test verifies same-host coordination. This is concurrency coordination, not an authorization control; it does not coordinate multiple hosts.
- SQLite file permissions rely on the host/container filesystem. SQLite is not encrypted by this application.

## Configure local production-mode test

In a shell, generate a random key directly into the environment without printing it as output:

```sh
export YIELDOPS_ENV=production
export YIELDOPS_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uv run uvicorn yieldops.api.main:app --host 127.0.0.1 --port 8000
```

Send the key in the Authorization bearer header from a trusted client. Do not place it in source control, shell history, screenshots, or logs. Environment variables can be inspected by privileged host/container users; this setup is suitable for local learning only. Production deployment should use a managed secret store or orchestrator secret mount and TLS termination.

## Known gaps

Static principals and roles are local configuration. They lack an external identity provider, tenant isolation, managed revocation, and rotation without restart. The optional IP-based limiter is in-process, has a 10,000-address memory cap, does not coordinate between workers, and can group clients behind a proxy. Forwarded headers are not trusted. The local Compose bind is loopback-only. No security scanner, penetration test, dependency audit, or external exposure test has been performed.

Agent approval uses a per-thread, 15-minute token. In-memory mode keeps it only in process memory; SQLite mode persists its digest and expiry plus decision/result fields for idempotent retries. It is not a production identity or approval ledger. There is no infrastructure execution tool in the application.

Optional PostgreSQL rate limiting coordinates fixed-window counts across replicas. It hashes direct client addresses and returns 503 when storage fails. Hashing does not anonymize addresses. Configure trusted proxy handling and consistent limits before deployment.

## Mounted credential files

Set `YIELDOPS_API_KEY_FILE`, `YIELDOPS_API_KEYS_JSON_FILE` or `YIELDOPS_METRICS_API_KEY_FILE` to a readable mounted file. Set only the file variable or its corresponding value. Files must contain UTF-8, be at most 64 KiB, and satisfy the same credential validation as environment values. A trailing newline is removed. Invalid or unreadable files prevent startup without printing their contents.

Credentials are loaded once at startup. Rotate the mounted secret and restart the API to apply changes. Restrict access to the mount and use a managed identity provider for production authentication. File mounts alone do not provide identity lifecycle management.
