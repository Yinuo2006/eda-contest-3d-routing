#!/usr/bin/env bash
set -euo pipefail
if [[ "${ENGINE_V9_PROCESS_ENV:-0}" == 1 ]]; then
  exec python3 "${ENGINE_TOOL_ROOT}/direct_grt.py" launch "$@"
fi
exec "$CAL_REAL_OPENROAD" -threads "$CAL_THREADS" "$@"
