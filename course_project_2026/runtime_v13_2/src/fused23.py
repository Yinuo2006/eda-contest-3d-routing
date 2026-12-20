"""Explicit three/four-process contracts and byte gates for fresh DEF fusion."""
import copy
from pathlib import Path
import re
import statistics
import common as c
import direct_grt
import finalize_results as f

ROLES = ('control', 'fused')
SPANS = ('fused_liberty', 'fused_lefs', 'fused_def', 'fused_cts_write',
         'fused_sdc', 'fused_derate', 'fused_rc')
ANCHOR = 'engine_span load_design {load_design 4_cts.odb 4_cts.sdc "Starting die-by-die global routing"}'


def scripts(mode):
    c.require(mode in ROLES, 'Unknown V23 import mode')
    return direct_grt.SCRIPTS if mode == 'control' else direct_grt.SCRIPTS[1:]


def rewrite(text, mode):
    scripts(mode)
    c.require(text.count(ANCHOR) == 1, 'Bottom load_design anchor changed')
    if mode == 'control': return text
    return text.replace(ANCHOR,
        'source $::env(ENGINE_TOOL_ROOT)/fused_load23.tcl\nengine_span load_design {fused23::load}')


def proof(folder, row, mode, threads):
    root = Path(folder)
    expected = scripts(mode)
    records = [c.read(p) for p in sorted((root/'diagnostics/processes').glob('*.json'))]
    c.require(sorted(r['script'] for r in records) == sorted(expected), 'V23 process set differs')
    for r in records:
        c.require(r.get('import_mode') == mode and r.get('validation_mode') == 'selected_rects' and
            r.get('bootstrap_mode') == 'shared_buffered' and r.get('makehome_mode') == 'fixed_root' and
            r.get('serialization_mode') == 'python_vars' and r.get('dont_write_bytecode') == '1',
            'Actual V23 process environment differs')
        c.require(r['fields']['NUM_CORES'] == r['fields']['CAL_THREADS'] == str(threads),
                  'Actual process threads differ')
    patch = c.read(root/'diagnostics/fused_import_patch.json')
    c.require(patch['mode'] == mode and patch['helper_sha256'] == c.sha(c.HERE/'fused_load23.tcl'),
              'V23 actual installed helper differs')
    flow_patch = c.read(root/'diagnostics/flow_timing_patch.json')
    flow = root/'work/flow/scripts_3D/global_route_die_by_die.tcl'
    c.require(patch['after'] == c.sha(flow) == flow_patch['global_route_die_by_die.tcl']['after'],
              'V23 installed flow changed')
    c.require(patch['pinned_load_cts_sha256'] == c.sha(c.HERE/'reference_flow/load_cts.tcl') and
              patch['pinned_load_design_sha256'] == c.sha(c.HERE/'reference_flow/load.tcl'),
              'Unrecognized source import/load_design')
    paths = c.read(root/'submission_output/paths.json')
    log = (Path(paths['LOG_DIR'])/'5_1_grt.log').read_text('utf-8', errors='replace')
    marker = 'ENGINE_V23_FUSED_IMPORT: original_DEF=1 separate_load_cts=0 bottom_read_db=0 checkpoint_written=1'
    c.require(log.count(marker) == int(mode == 'fused'), 'Missing/duplicate fused import marker')
    spans = [p for p in row['profile_spans'] if p['label'] in SPANS]
    c.require(sorted(p['label'] for p in spans) == (sorted(SPANS) if mode == 'fused' else []),
              'Unexpected/missing/duplicate inline operation')
    c.require(all(p['return_code'] == 0 for p in spans), 'Failed inline import operation')
    c.require(('load_cts' in row['stages']) == (mode == 'control'), 'Unexpected separate load_cts stage')
    for name in ('load_cts.tcl', 'load.tcl'):
        live = root/'work/flow'/('scripts_3D' if name == 'load_cts.tcl' else 'scripts')/name
        c.require(c.sha(live) == c.sha(c.HERE/'reference_flow'/name), 'Original load source changed: '+name)
    cts = Path(paths['RESULTS_DIR'])/'4_cts.odb'
    c.require(cts.is_file() and cts.stat().st_size > 0, 'Missing fresh CTS checkpoint')
    return dict(mode=mode, expected_processes=list(expected), actual_process_count=len(records),
        process_threads=threads, CTS_sha256=c.sha(cts), CTS_bytes=cts.stat().st_size,
        CTS_byte_equality_required=False, final_ODB_and_guides_byte_equality_required=True,
        inline_spans=spans, upper_and_finalizer_isolated=True, all_import_sources_pinned=True)


def frozen_contract(reference, current, mode, threads, output):
    # The removed load_cts process is the ONLY command-set change. Same selected fields,
    # argv, routing parameters and existing-path normalization for every retained process.
    scripts(mode)
    c.require(threads in (1,2,4,8,16,32), 'Unknown actual thread count')
    expected = copy.deepcopy(reference)
    c.require(set(expected) == set(direct_grt.SCRIPTS), 'Unknown frozen process set')
    for row in expected.values():
        for key in ('CAL_THREADS', 'NUM_CORES'):
            c.require(row['fields'][key] == '32', 'Unknown historical thread record')
            row['fields'][key] = str(threads)
    if mode == 'fused': expected.pop('load_cts.tcl')
    return direct_grt.compare(expected, current, output)


def paired_contract(left, right, output):
    c.require(set(left) == set(scripts('control')), 'Invalid control process contract')
    c.require(set(right) == set(scripts('fused')), 'Invalid fused process contract')
    return direct_grt.compare({k:v for k,v in left.items() if k != 'load_cts.tcl'}, right, output)


def equivalence(reference, row):
    # Process-count assertions belong to proof(), not the physical GRT metrics.
    # Retain every die's overflow/usage/length/vias field and the search weight.
    a, b = copy.deepcopy(reference), copy.deepcopy(row)
    for obj in (a, b):
        obj['screen_proof'] = {k:obj['screen_proof'][k] for k in ('weight', 'dies')}
    return f.equivalence(a, b)


def timings(rounds):
    good = [rd for rd in rounds if all(rd['arms'].get(k, {}).get('status') == 'success' and
        rd['arms'][k].get('equivalence', {}).get('equivalent') for k in ROLES) and
        rd.get('full_configuration_comparison', {}).get('equal') and
        rd.get('live_guide_check_comparison', {}).get('equal')]
    result = f.timings(good, 'fused')
    for p in result['pairs']: p['saved_seconds'] = p['control_entry']-p['trial_entry']
    if good:
        result['median_paired_saved_seconds'] = statistics.median(p['saved_seconds'] for p in result['pairs'])
        result['stage_medians'] = {k:{label:statistics.median(rd['arms'][k]['stages'].get(label, {}).get('wall_seconds', 0)
            for rd in good) for label in ('prepare_flow', 'make_vars', 'load_cts', 'grt_make')} for k in ROLES}
    return result
