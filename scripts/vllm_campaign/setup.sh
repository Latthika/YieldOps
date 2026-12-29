#!/usr/bin/env bash
set -euo pipefail
umask 077
mount=/mnt/yieldops
root=$mount/v06
# These checks precede every write, including environment creation.
[[ -d "$mount" && ! -L "$mount" && "$(realpath "$mount")" == "$mount" ]]
mountpoint -q "$mount"
[[ "$(stat -c %d "$mount")" != "$(stat -c %d /)" ]]
if [[ ! -d "$root" ]]; then
  [[ "$(df -B1 --output=avail "$mount" | tail -1)" -ge 30000000000 ]]
fi
[[ "$(uname -m)" == x86_64 ]]
[[ ! -L "$root" ]]
exec 9<"$mount"
flock -n 9
lockfile="$mount/source/scripts/vllm_campaign/requirements-linux-x86_64-py311.txt"
[[ -f "$lockfile" && ! -L "$lockfile" ]]
lock_hash=$(sha256sum "$lockfile")
boot_id=$(cat /proc/sys/kernel/random/boot_id)
[[ "${1:-}" == --approve-shutdown ]]
[[ -x /usr/bin/python3.11 ]]
/usr/bin/python3.11 -IB -c "import ensurepip"
command -v nvidia-smi >/dev/null
# Reserve shutdown before installing. Kernel uptime conservatively includes
# preparation before login. Requires owner-approved, noninteractive sudo.
[[ "${2:-}" =~ ^[0-9]{10}$ ]]
now=$(date +%s)
(( $2 <= now ))
elapsed=$(awk '{print int($1+1)}' /proc/uptime)
owner_elapsed=$((now-$2))
(( elapsed >= owner_elapsed )) || elapsed=$owner_elapsed
remaining=$((10800-elapsed-60))
(( elapsed < 2400 && remaining >= 3600 ))
# Resume only on the original boot, with the original inputs and deadlines.
if [[ -d "$root" ]]; then
  read -r deadline setup_deadline started original_boot < "$root/setup-clock"
  [[ "$started" == "$2" && "$original_boot" == "$boot_id" ]]
  [[ "$(cat "$root/setup-lock-hash")" == "$lock_hash" ]]
else
  # shutdown accepts minutes. Round down to stay within the hard limit.
  sudo -n /sbin/shutdown -P "+$((remaining/60))" "YieldOps GPU campaign time limit"
  deadline=$((now+remaining/60*60))
  setup_deadline=$((now+2400-elapsed))
  mkdir -m 700 "$root"
  printf '%s %s %s %s\n' "$deadline" "$setup_deadline" "$2" "$boot_id" > "$root/setup-clock"
  printf '%s\n' "$lock_hash" > "$root/setup-lock-hash"
  printf '%s\n' "$deadline" > "$root/deadline"
fi
(( now < setup_deadline && now < deadline ))
[[ ! -f "$root/setup-complete" ]] || exit 0
within_setup_window() {
  local seconds_left
  seconds_left=$((setup_deadline-$(date +%s)))
  (( seconds_left > 0 )) || return 1
  if (( seconds_left < $1 )); then
    timeout "$seconds_left" "${@:2}"
  else
    timeout "$@"
  fi
}
# Keep all writable library paths on the data disk.
unset PYTHONPATH PYTHONHOME HF_TOKEN HUGGING_FACE_HUB_TOKEN
unset PIP_INDEX_URL PIP_EXTRA_INDEX_URL PIP_TARGET PIP_PREFIX PIP_USER
export HOME="$root/home" TMPDIR="$root/tmp" XDG_CACHE_HOME="$root/cache"
export HF_HOME="$root/cache/hf" PIP_CACHE_DIR="$root/cache/pip"
export TMP="$TMPDIR" TEMP="$TMPDIR"
export XDG_CONFIG_HOME="$root/config" XDG_DATA_HOME="$root/data" XDG_STATE_HOME="$root/state"
export HF_HUB_CACHE="$root/cache/hf/hub" HF_XET_CACHE="$root/cache/hf/xet"
export TORCH_HOME="$root/cache/torch-home" RAY_TMPDIR="$root/tmp"
export HF_HUB_DISABLE_TELEMETRY=1 PIP_NO_INPUT=1
export CUDA_CACHE_PATH="$root/cache/cuda" TRITON_CACHE_DIR="$root/cache/triton"
export TORCHINDUCTOR_CACHE_DIR="$root/cache/torch" VLLM_CACHE_ROOT="$root/cache/vllm"
export PYTHONNOUSERSITE=1 PIP_CONFIG_FILE=/dev/null PYTHONPYCACHEPREFIX="$root/cache/pyc"
mkdir -p "$HOME" "$TMPDIR" "$XDG_CACHE_HOME" "$root/results"
cd "$root"
step() {
  local name=$1
  shift
  [[ ! -f ".$name.done" ]] || return 0
  within_setup_window "$@"
  touch ".$name.done"
}
step venv 120 /usr/bin/python3.11 -m venv env
step packages 900 env/bin/python -I -m pip --isolated install --no-deps --require-hashes \
  --only-binary=:all: --disable-pip-version-check --index-url https://pypi.org/simple -r "$lockfile"
step pip-check 90 env/bin/python -I -m pip check
if [[ ! -f .environment.done ]]; then
  within_setup_window 30 env/bin/python -I -m pip freeze > results/environment.txt.tmp
  mv results/environment.txt.tmp results/environment.txt
  touch .environment.done
fi
step gpu-probe 180 env/bin/python -IB - <<'PYCODE'
import torch
import vllm
assert vllm.__version__ == "0.11.2" and torch.version.cuda == "12.8"
assert torch.cuda.device_count() == 1 and torch.cuda.get_device_capability() == (7, 5)
assert "T4" in torch.cuda.get_device_name()
assert (torch.ones((32, 32), device="cuda", dtype=torch.float16) @ torch.ones((32, 32), device="cuda", dtype=torch.float16))[0, 0].item() == 32
PYCODE
cat > environment.sh <<ENV
export HOME="$root/home" TMPDIR="$root/tmp" XDG_CACHE_HOME="$root/cache"
export HF_HOME="$root/cache/hf" PIP_CACHE_DIR="$root/cache/pip"
export TMP="$root/tmp" TEMP="$root/tmp"
export XDG_CONFIG_HOME="$root/config" XDG_DATA_HOME="$root/data" XDG_STATE_HOME="$root/state"
export HF_HUB_CACHE="$root/cache/hf/hub" HF_XET_CACHE="$root/cache/hf/xet"
export TORCH_HOME="$root/cache/torch-home" RAY_TMPDIR="$root/tmp"
export CUDA_CACHE_PATH="$root/cache/cuda" TRITON_CACHE_DIR="$root/cache/triton"
export TORCHINDUCTOR_CACHE_DIR="$root/cache/torch" VLLM_CACHE_ROOT="$root/cache/vllm"
export HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export VLLM_ATTENTION_BACKEND=TRITON_ATTN
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="/mnt/yieldops/source:/mnt/yieldops/source/src"
ENV
step model 600 env/bin/python -IB - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(repo_id="Qwen/Qwen2.5-1.5B-Instruct",
    revision="989aa7980e4cf806f80c7fef2b1adb7bc71aa306", local_dir="model",
    allow_patterns=["*.json", "*.safetensors", "*.txt", "LICENSE", "*.jinja"])
PY
touch setup-complete
