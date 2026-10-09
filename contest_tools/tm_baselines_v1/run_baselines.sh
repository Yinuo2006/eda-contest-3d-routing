#!/usr/bin/env bash
# =============================================================================
# run_baselines.sh — run the 6 public Open3DBench GRT baselines (die-by-die)
# and the binary DRT/DRC/STA evaluator, capturing wall time, peak memory and
# the final metrics for each case.
#
# Cases owned: ariane133, ariane136, bp, bp_multi, bp_quad, swerv_wrapper
# Variant name: tm_baseline_v1
# =============================================================================
set -uo pipefail

# ---- config (override via env if needed) ----
REPO="${REPO:-D:/Open3DBench}"
IMAGE="${IMAGE:-gaocr/3dbench-contest:20260914}"
INPUT_ROOT="input/open3dbench_8cases_post_hbt_input_20260724"
VARIANT="tm_baseline_v1"

# Deliverables live next to this script.
DELIV="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOGDIR="$DELIV/logs"
mkdir -p "$LOGDIR"

# bp_quad is run last: it is ~24x larger than swerv_wrapper and the likeliest
# to hit the 15.5 GiB Docker memory ceiling (swerv_wrapper DRT peaked at ~8.9 GB).
CASES=(bp_multi ariane133 ariane136 bp bp_quad)

BASELINE_CSV="$DELIV/baseline_summary.csv"
RESOURCE_CSV="$DELIV/resource_summary.csv"

cd "$REPO" || { echo "ERROR: repo not found: $REPO"; exit 2; }

# ---- in-container measurement wrapper ----
# Runs a command and prints a machine-readable line:
#   MEASURE|rc=<rc>|wall_s=<seconds>|peak_bytes=<cgroup memory.peak>
# Written here and executed inside the container (mounted at $REPO).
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

# ---- docker invocation (run as root; no --user to avoid utime EPERM) ----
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

# run_step <case> <step> <extra-args...>  -> appends to LOGDIR/<case>_<step>.log
run_step() {
  local case=$1 step=$2; shift 2
  local log="$LOGDIR/${case}_${step}.log"
  echo "=== [$(date '+%F %T')] $case $step START ===" | tee -a "$log"
  docker_cmd /workspace/Open3DBench/.contest/measure_cmd.sh \
    /opt/contest/bin/contest "$step" "$case" "$@" >> "$log" 2>&1
  local rc=$?
  echo "=== [$(date '+%F %T')] $case $step END rc=$rc ===" | tee -a "$log"
  return "$rc"
}

# measure_of <logfile>  -> prints "wall_s peak_bytes rc"
measure_of() {
  local m
  m=$(grep '^MEASURE|' "$1" 2>/dev/null | tail -1)
  if [[ -z "$m" ]]; then
    printf '  \n'
  else
    printf '%s\n' "$m" | sed -E 's/^MEASURE\|rc=([0-9-]+)\|wall_s=([0-9]*)\|peak_bytes=([0-9]*)/\2 \3 \1/'
  fi
}

metrics_row() {
  python "$DELIV/extract_metrics.py" "$1"
}

mb() { awk -v b="${1:-0}" 'BEGIN { printf "%.1f", b/1048576 }'; }

# ---- init CSVs (idempotent; rewrites header each run) ----
init_csv() {
  printf 'case\ttns_ns\twns_ns\tdrc\tdrt_wirelength_um\thbt_count\tevaluator_runtime_s\tlegal\tstatus\n' > "$BASELINE_CSV"
  printf 'case\tstage\twall_s\tpeak_memory_mb\trc\tnotes\n' > "$RESOURCE_CSV"

  # swerv_wrapper already completed; fold in its confirmed results.
  local sw_m="reports/swerv_wrapper/$VARIANT/metrics.json"
  if [[ -f "$sw_m" ]]; then
    printf 'swerv_wrapper\t%s\tOK\n' "$(metrics_row "$sw_m")" >> "$BASELINE_CSV"
  fi
  printf 'swerv_wrapper\tevaluate\t3079\t8916.8\t0\tmatches official baseline; DRT upper-pass peak 7475.7 MB; run-grt not separately recorded\n' >> "$RESOURCE_CSV"
}

# ---- main ----
main() {
  echo "Repo:       $REPO"
  echo "Image:      $IMAGE"
  echo "Variant:    $VARIANT"
  echo "Deliveries: $DELIV"
  echo "Cases:      ${CASES[*]}"
  echo

  init_csv

  local case grt_rc eval_rc grt_wall grt_peak eval_wall eval_peak grt_mb eval_mb
  for case in "${CASES[@]}"; do
    echo
    echo "############################################################"
    echo "# $case"
    echo "############################################################"

    run_step "$case" run-grt "$INPUT_ROOT" "$VARIANT"
    grt_rc=$?
    read -r grt_wall grt_peak _ < <(measure_of "$LOGDIR/${case}_run-grt.log")
    grt_mb=$(mb "${grt_peak:-0}")

    eval_wall=; eval_peak=; eval_rc=
    if [[ "$grt_rc" -eq 0 ]]; then
      run_step "$case" evaluate "$INPUT_ROOT" "output/$case/$VARIANT" "reports/$case/$VARIANT"
      eval_rc=$?
      read -r eval_wall eval_peak _ < <(measure_of "$LOGDIR/${case}_evaluate.log")
    fi
    eval_mb=$(mb "${eval_peak:-0}")

    printf '%s\trun-grt\t%s\t%s\t%s\t%s\n' "$case" "${grt_wall:-}" "$grt_mb" "$grt_rc" "" >> "$RESOURCE_CSV"
    printf '%s\tevaluate\t%s\t%s\t%s\t%s\n' "$case" "${eval_wall:-}" "$eval_mb" "${eval_rc:-}" "" >> "$RESOURCE_CSV"

    local mf="reports/$case/$VARIANT/metrics.json"
    if [[ -f "$mf" ]]; then
      printf '%s\t%s\tOK\n' "$case" "$(metrics_row "$mf")" >> "$BASELINE_CSV"
    else
      printf '%s\t\t\t\t\t\t\t\tFAILED\n' "$case" >> "$BASELINE_CSV"
    fi

    echo "[done] $case  grt_rc=$grt_rc eval_rc=$eval_rc  eval_peak=${eval_mb} MB"
  done

  echo
  echo "===== FINISHED ====="
  echo "baseline_summary.csv:"
  cat "$BASELINE_CSV"
  echo
  echo "resource_summary.csv:"
  cat "$RESOURCE_CSV"
}

main "$@"
