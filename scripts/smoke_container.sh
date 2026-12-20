#!/usr/bin/env bash
set -euo pipefail

image="${1:?provide an already built image name}"
container_id=""
cleanup() {
  if [ -n "$container_id" ]; then
    docker rm --force "$container_id" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

# No host ports or persistent volumes are exposed.
container_id=$(docker run --detach --read-only --cap-drop ALL \
  --security-opt no-new-privileges --tmpfs /tmp:rw,nosuid,noexec,size=16m \
  "$image")

for attempt in $(seq 1 40); do
  if docker exec "$container_id" python -c \
    "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)" \
    >/dev/null 2>&1; then
    break
  fi
  if [ "$attempt" -eq 40 ]; then
    docker logs "$container_id"
    exit 1
  fi
  sleep 1
done

docker exec "$container_id" python -c '
import json
import os
import urllib.request
assert os.getuid() != 0
base = "http://127.0.0.1:8000"
request = urllib.request.Request(
    base + "/v1/inference",
    data=json.dumps({"prompt": "synthetic container smoke test"}).encode(),
    headers={"Content-Type": "application/json"},
)
with urllib.request.urlopen(request, timeout=5) as response:
    result = json.load(response)
assert result["telemetry"]["success"] is True
assert result["telemetry"]["provenance"] == "simulated"
with urllib.request.urlopen(base + "/v1/telemetry/summary", timeout=5) as response:
    assert json.load(response)["request_count"] >= 1
print("Container readiness, non-root runtime and inference smoke passed")
'
