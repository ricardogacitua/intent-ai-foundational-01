#!/usr/bin/env bash

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PYTHON="${PYTHON:-python3}"

export PYTHONDONTWRITEBYTECODE=1

exec "$PYTHON" \
    "$ROOT/reproduction/run_reproduction.py" \
    "$@"
