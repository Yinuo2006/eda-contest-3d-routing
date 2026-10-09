#!/usr/bin/env bash
# =============================================================================
# run_bp_quad_32g.sh — retry bp_quad after raising Docker memory (15.51 -> 27.41 GiB)
# Same pipeline as run_baselines.sh, single case, new variant tm_baseline_v1_32g.
# =============================================================================
set -uo pipefail

REPO="D:/Open3DBench"
IMAGE="gaocr/3dbench-contest:20260914"
INPUT_ROOT="input/open3dbench_8cases_post_hbt_input_20260724"
VARIANT="tm_baseline_v1_32g"

DELIV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOGDIR="$DELIV/logs"
mkdir -p "$LOGDIR"

cd "$REPO" || { echo "ERROR: repo not found: $REPO"; exit 2; }

# in-container measurement wrapper (same as run_baselines.sh)
MEASURE_SH="$REPO/.contest/measure_cmd.sh"
cat > "$MEASURE_SH" <<'EOF'
#!/usr/bin/env bash
set -uo pipefail
t0=$(date +%s)
"$@"
rc=$?
t1=$(date +%s)
peak=$(cat /sys/fs/cgroup/memory.peak 2>/dev/null || echo 0)
printf 'MEASURE|rc=%s|wall_s=%s|peak_bytes=%s\n' "$rc" "$((t1-t0))" "$peak"
exit "$rc"
EOF

docker_cmd() {
  MSYS_NO_PATHCONV=1 docker run --rm --init --entrypoint /bin/bash \
    --ulimit stack=-1:-1 \
    -e HOME=/workspace/Open3DBench/.contest/home \
    -e CONTEST_ROOT=/workspace/Open3DBench \
    -v "$REPO:/workspace/Open3DBench" \
    -v "$REPO/OpenROAD-GRT:/workspace/Open3DBench/OpenROAD-GRT-HBT:ro" \
    -w /workspace/Open3DBench \
    "$IMAGE" "$@"
}

run_step() {
  local step=$1; shift
  local log="$LOGDIR/bp_quad_32g_${step}.log"
  echo "=== [$(date '+%F %T')] bp_quad $step START ===" | tee -a "$log"
  docker_cmd /workspace/Open3DBench/.contest/measure_cmd.sh \
    /opt/contest/bin/contest "$step" bp_quad "$@" >> "$log" 2>&1
  local rc=$?
  echo "=== [$(date '+%F %T')] bp_quad $step END rc=$rc ===" | tee -a "$log"
  return "$rc"
}

echo "=== bp_quad retry | variant=$VARIANT | $(date '+%F %T') ==="

run_step run-grt "$INPUT_ROOT" "$VARIANT"
grt_rc=$?
echo "GRT rc=$grt_rc"

eval_rc=
if [[ "$grt_rc" -eq 0 ]]; then
  run_step evaluate "$INPUT_ROOT" "output/bp_quad/$VARIANT" "reports/bp_quad/$VARIANT"
  eval_rc=$?
  echo "EVAL rc=$eval_rc"
fi

echo "===== bp_quad retry DONE grt_rc=$grt_rc eval_rc=$eval_rc | $(date '+%F %T') ====="

for f in "$LOGDIR"/bp_quad_32g_*.log; do
  echo "--- $f ---"
  grep '^MEASURE|' "$f" | tail -1
done

MF="reports/bp_quad/$VARIANT/metrics.json"
if [[ -f "$MF" ]]; then
  echo "--- metrics.json ---"
  cat "$MF"
fi
