#!/usr/bin/env bash
# No Git, materialize, compilation, history lookup, or evaluator inside this entry.
set -euo pipefail
source /opt/contest/lib/common.sh
export CONTEST_EVALUATOR_MODE=0
export BASELINE_ROOT MATERIALIZED_OPEN3D
export CAL_CONFIG_REL
CAL_CONFIG_REL=$(case_config "$CAL_CASE")
export CAL_FLOW_ROOT="${CAL_RUN_WORK}/flow"
export CAL_DESIGN_CONFIG="${CAL_FLOW_ROOT}/${CAL_CONFIG_REL}"
timed() { python3 "${ENGINE_TOOL_ROOT}/route_support.py" timed "$@"; }
timed prepare_flow python3 "${ENGINE_TOOL_ROOT}/route_support.py" prepare
cp "${ENGINE_TOOL_ROOT}/openroad.sh" "${CAL_RUN_WORK}/openroad"
chmod 755 "${CAL_RUN_WORK}/openroad"
export OPENROAD_EXE="${CAL_RUN_WORK}/openroad"
export NUM_CORES="$CAL_THREADS" OMP_NUM_THREADS="$CAL_THREADS"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
route_args='-allow_congestion -verbose -congestion_iterations 2'
if [[ "$ENGINE_NAME" == cugr ]]; then route_args+=' -use_cugr'; fi
make_args=("DESIGN_CONFIG=$CAL_DESIGN_CONFIG" "FLOW_VARIANT=$CAL_VARIANT"
  "WORK_HOME=$CAL_RUN_WORK" "OPENROAD_EXE=$OPENROAD_EXE" "NUM_CORES=$CAL_THREADS"
  "SCRIPTS_DIR=${CAL_FLOW_ROOT}/scripts" "UTILS_DIR=${CAL_FLOW_ROOT}/util"
  "PLATFORM_DIR=${CAL_FLOW_ROOT}/platforms/nangate45_3D"
  "FASTROUTE_TCL=${CAL_FLOW_ROOT}/platforms/nangate45_3D/fastroute.tcl"
  'GRT_PREPARE_TCL=' 'GLOBAL_ROUTING_LAYER_ADJUSTMENT=0.5'
  "GLOBAL_ROUTE_ARGS=$route_args" 'TIME_CMD=')
cd "$CAL_FLOW_ROOT"
if [[ -n "${ENGINE_V16_MAKEHOME_MODE:-}" ]]; then
  timed make_vars python3 "${ENGINE_TOOL_ROOT}/makehome16.py" run "${make_args[@]}" vars
else
  timed make_vars make "${make_args[@]}" vars
fi
set -a
source vars.sh
set +a
export NUM_CORES="$CAL_THREADS" OPENROAD_EXE="${CAL_RUN_WORK}/openroad"
[[ "${GLOBAL_ROUTE_ARGS:-}" == "$route_args" ]] || die "GRT arguments did not reach vars.sh"
[[ "${GRT_PREPARE_TCL:-}" == '' && "${GLOBAL_ROUTING_LAYER_ADJUSTMENT:-}" == '0.5' ]] || die 'Unexpected routing overrides'
[[ "$PLATFORM_DIR" == "${CAL_FLOW_ROOT}/platforms/nangate45_3D" ]] || die 'Unexpected PDK'
[[ "$RESULTS_DIR" == "$CAL_RUN_WORK/"* && "$LOG_DIR" == "$CAL_RUN_WORK/"* && "$REPORTS_DIR" == "$CAL_RUN_WORK/"* ]] || die 'Work paths escape fresh arm'
mkdir -p "$RESULTS_DIR" "$LOG_DIR" "$REPORTS_DIR"
cp "${CAL_INPUT}/4_1_cts.def" "${RESULTS_DIR}/4_1_cts.def"
cp "${CAL_INPUT}/4_cts.sdc" "${RESULTS_DIR}/4_cts.sdc"
if [[ "$ENGINE_V23_IMPORT_MODE" == control ]]; then
  timed load_cts "$OPENROAD_EXE" -exit -no_init "${CAL_FLOW_ROOT}/scripts_3D/load_cts.tcl"
  mv "${RESULTS_DIR}/my_cts.odb" "${RESULTS_DIR}/4_cts.odb"
elif [[ "$ENGINE_V23_IMPORT_MODE" != fused ]]; then
  die 'Unknown V23 import mode'
fi
if [[ "$ENGINE_V9_FLOW_MODE" == direct ]]; then
  timed grt_make python3 "${ENGINE_TOOL_ROOT}/direct_grt.py" run
elif [[ "$ENGINE_V9_FLOW_MODE" == control ]]; then
  timed grt_make make "${make_args[@]}" do-5_1_grt
else
  die 'Unknown V9 flow mode'
fi
python3 "${ENGINE_TOOL_ROOT}/route_support.py" finish
