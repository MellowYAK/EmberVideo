#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
# Set EMBER_SKIP_SYSTEM_PACKAGES=1 when dependencies are already provisioned.
if [[ "${EMBER_SKIP_SYSTEM_PACKAGES:-0}" != 1 ]]; then
    elevate=()
    if [[ "$(id -u)" != 0 ]]; then elevate=(sudo); fi
    if command -v apt-get >/dev/null; then
        "${elevate[@]}" apt-get update
        "${elevate[@]}" apt-get install -y python3 python3-venv python3-pip ffmpeg libsndfile1 openssh-client
    elif command -v dnf >/dev/null; then
        "${elevate[@]}" dnf install -y python3 python3-pip libsndfile openssh-clients
    fi
fi
exec python3 scripts/bootstrap.py "$@"
