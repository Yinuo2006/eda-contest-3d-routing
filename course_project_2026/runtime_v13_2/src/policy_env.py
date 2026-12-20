import common as c
CONFIGS={"control":("pattern",512)}
RESOURCE69={"control":"off"}
SWEEPS62={"control":"off"}
BATCHES={"control":8}
DETOURS={"control":"far"}
SELECT_MODES={"control":"legacy"}
def environment(folder,threads,role):
    c.require(threads==8 and role in CONFIGS,'Invalid CPU budget or role')
    mode,budget=CONFIGS[role]
    return dict(ENGINE_V81_ITERATIONS='2',ENGINE_V39_NDR_BATCH='all',ENGINE_V69_COST=RESOURCE69[role],ENGINE_V62_SWEEP=SWEEPS62[role],ENGINE_V37_BATCH_NETS=str(BATCHES[role]),ENGINE_V43_DETOUR=DETOURS[role],ENGINE_V36_MODE=SELECT_MODES[role],ENGINE_V3_RESOURCE_MODE='spatial',ENGINE_V3_RESOURCE_DIRECTORY=str(folder/'capacity'),
        ENGINE_V4_STAGE_PROFILE='1',ENGINE_V4_STAGE_DIRECTORY=str(folder/'stages'),
        ENGINE_V6_SEARCH_MODE='batch',ENGINE_V6_WORKERS='8',ENGINE_V6_BATCH_DIRECTORY=str(folder/'batch'),
        ENGINE_V8_ENTRY_MODE='fast_vars',ENGINE_V8_CAPTURE_VARS='1',
        ENGINE_V9_FLOW_MODE='direct',ENGINE_V9_PROCESS_ENV='1',ENGINE_V10_QUEUE='binary',ENGINE_V11_WEIGHT='1',
        ENGINE_V12_MODE=mode,ENGINE_V12_MAZE_BUDGET=str(budget),ENGINE_V14_FINALIZE_MODE='lean',
        ENGINE_V15_BOOTSTRAP_MODE='shared_buffered',ENGINE_V16_MAKEHOME_MODE='fixed_root',
        ENGINE_V17_VARS_MODE='python_vars',ENGINE_V19_CHECK_MODE='selected_rects',ENGINE_V23_IMPORT_MODE='fused',
        ENGINE_V24_SCHEDULE_MODE='overlap',ENGINE_V26_TAIL_MODE='preload6',ENGINE_V27_CHECK_MODE='selected',
        ENGINE_V28_CHECK_SCHEDULE='parallel',ENGINE_V29_CHECK_DISPATCH='native',ENGINE_V30_GUIDE_PARSE_MODE='fast',
        ENGINE_V34_MERGE_MODE='bulk',ENGINE_V27_PROFILE_PATH=str(folder/'routing/diagnostics/defcheck27_profile.jsonl'),
        ENGINE_V24_THREAD_BUDGET=str(threads),PYTHONDONTWRITEBYTECODE='1')
