#!/usr/bin/env bash
set -euo pipefail
root=/mnt/yieldops/v06
[[ "${1:-}" == --shutdown && -f "$root/deadline" && ! -L "$root" ]]
mountpoint -q /mnt/yieldops
[[ "$(stat -c %d /mnt/yieldops)" != "$(stat -c %d /)" ]]
# The campaign owns its server process group and stops it on normal exit.
# Power off the approved dedicated VM even if the operator lost a terminal.
# Leave all evidence and the separate disk intact.
sudo -n /sbin/shutdown -P now "YieldOps GPU campaign complete"
