#!/usr/bin/env bash
# =============================================================================
# eval_bp_quad_swap24.sh — re-run bp_quad EVALUATE only (GRT already done),
# after raising WSL2 swap 7 -> 24 GiB. The prior evaluate died in a global OOM
# (RAM 27.4 GiB + swap 7 GiB exhausted during bottom-die DRT detail routing).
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

LOG="$LOGDIR/bp_quad_32g_evaluate_swap24.log"
echo "=== [$(date '+%F %T')] bp_quad evaluate (swap=24GiB) START ===" | tee -a "$LOG"
docker_cmd /workspace/Open3DBench/.contest/measure_cmd.sh \
  /opt/contest/bin/contest evaluate bp_quad "$INPUT_ROOT" "output/bp_quad/$VARIANT" "reports/bp_quad/$VARIANT" >> "$LOG" 2>&1
rc=$?
echo "=== [$(date '+%F %T')] bp_quad evaluate END rc=$rc ===" | tee -a "$LOG"

grep '^MEASURE|' "$LOG" | tail -1

MF="reports/bp_quad/$VARIANT/metrics.json"
if [[ -f "$MF" ]]; then
  echo "--- metrics.json ---"
  cat "$MF"
fi
