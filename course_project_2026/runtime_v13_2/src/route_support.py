"""Guest entry subcommands and explicit Tcl timing instrumentation."""
import os
from pathlib import Path
import shutil
import sys
import common as c
import prepare_flow
import entry_vars
import direct_grt
import finalize_patch
import bootstrap15
import validation19
import fused23
import schedule24
import tail26
import check27
import check28
import check29


def one(text, old, new):
    c.require(text.count(old) == 1, 'Flow instrumentation anchor changed: '+old[:100])
    return text.replace(old, new)


def instrument(text, name):
    # All edits apply identically to both engines, except the documented flag.
    lines = text.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.startswith('load_design '):
            lines[i] = 'engine_span load_design {'+line.rstrip('\n')+'}\n'
    text = 'source $::env(ENGINE_TOOL_ROOT)/profile.tcl\n'+''.join(lines)
    if name == 'global_route_die_by_die.tcl':
        text = one(text, 'global_route -guide_file $::env(RESULTS_DIR)/route_bottom.guide \\\n',
                   'engine_span global_route_bottom {global_route -guide_file $::env(RESULTS_DIR)/route_bottom.guide \\\n')
        text = one(text, '  {*}$grt_args\n', '  {*}$grt_args}\n')
        text = one(text, '  exec [openroad_exe] -exit -no_init $pass_script > $log_file 2>&1',
                   '  engine_span upper_subprocess {exec [openroad_exe] -exit -no_init $pass_script > $log_file 2>&1}')
        text = one(text, '  exec [openroad_exe] -exit -no_init $script > $log_file 2>&1',
                   '  engine_span finalize_subprocess {exec [openroad_exe] -exit -no_init $script > $log_file 2>&1}')
        text = one(text, '  exec python3 {*}$cmd', '  engine_span merge_guides {exec python3 {*}$cmd}')
        if 'ENGINE_V34_MERGE_MODE' in os.environ:
            text = one(text, 'set merge_py $::env(SCRIPTS_DIR)/../scripts_3D/merge_route_guides.py',
                'set merge_py $::env(ENGINE_TOOL_ROOT)/merge34.py')
        text = one(text, 'validate_merged_guides_if_enabled $::env(RESULTS_DIR)\n',
                   'engine_span guide_validation {validate_merged_guides_if_enabled $::env(RESULTS_DIR)}\n')
    elif name == 'global_route_single_pass.tcl':
        text = one(text, 'global_route -guide_file $::env(GRT_PASS_GUIDE_OUT) {*}$grt_args',
                   'engine_span global_route_upper {global_route -guide_file $::env(GRT_PASS_GUIDE_OUT) {*}$grt_args}')
    elif name == 'finalize_die_by_die_grt.tcl':
        for label,command in (
            ('finalize_read_guides','read_guides $guide_file'),
            ('finalize_ideal_clock','set_ideal_network [all_clocks]'),
            ('finalize_propagated_clock','set_propagated_clock [all_clocks]'),
            ('finalize_reference_sdc','source [file join $::env(SCRIPTS_DIR) "write_ref_sdc.tcl"]'),
            ('finalize_write_db','write_db $::env(RESULTS_DIR)/5_1_grt.odb')):
            text=one(text,command,'engine_span '+label+' {'+command+'}')
        text=one(text,'catch {estimate_parasitics -global_routing}',
                 'catch {engine_span finalize_estimate {estimate_parasitics -global_routing}}')
    import native_cone_flow261
    text=native_cone_flow261.instrument(text,name)
    return text


def prepare():
    if 'ENGINE_V15_BOOTSTRAP_MODE' in os.environ:
        bootstrap15.prepare(os.environ)
    else:
        prepare_flow.prepare(os.environ)
    direct_grt.validate(os.environ['CAL_FLOW_ROOT'])
    entry_vars.install(os.environ['CAL_FLOW_ROOT'], os.environ['CAL_DIAG'], os.environ['ENGINE_V8_ENTRY_MODE'])
    if 'ENGINE_V19_CHECK_MODE' in os.environ:
        validation19.install(os.environ['CAL_FLOW_ROOT'], os.environ['CAL_DIAG'], os.environ['ENGINE_V19_CHECK_MODE'])
    if 'ENGINE_V27_CHECK_MODE' in os.environ:
        check27.install(os.environ['CAL_FLOW_ROOT'],os.environ['CAL_DIAG'],os.environ['ENGINE_V27_CHECK_MODE'])
    scripts = Path(os.environ['CAL_FLOW_ROOT'])/'scripts_3D'
    if 'ENGINE_V34_MERGE_MODE' in os.environ:
        c.require(c.sha(scripts/'merge_route_guides.py')==c.sha(c.HERE/'reference_merge34.py'), 'Installed guide merger differs from frozen reference')
    mode = os.environ.get('ENGINE_V23_IMPORT_MODE', 'control')
    fused23.scripts(mode)
    for name, live in (('load_cts.tcl', scripts/'load_cts.tcl'),
                       ('load.tcl', scripts.parent/'scripts/load.tcl')):
        c.require(c.sha(live) == c.sha(c.HERE/'reference_flow'/name), 'Unknown original import source: '+name)
    proof = {}
    for name in ('global_route_die_by_die.tcl', 'global_route_single_pass.tcl',
                 'finalize_die_by_die_grt.tcl'):
        p = scripts/name
        old = c.sha(p)
        c.require(old == c.sha(c.HERE/'reference_flow'/name), 'Installed flow source differs: '+name)
        with p.open('r', encoding='utf-8') as f:
            text = instrument(f.read(), name)
        if name == 'global_route_die_by_die.tcl' and 'ENGINE_V19_CHECK_MODE' in os.environ:
            text = validation19.instrument(text)
        if name == 'finalize_die_by_die_grt.tcl' and 'ENGINE_V14_FINALIZE_MODE' in os.environ:
            text = finalize_patch.rewrite(text)
        if name == 'global_route_die_by_die.tcl':
            text = fused23.rewrite(text, mode)
            text=one(text,'exec python3 $export_py $def_file $list_dir',
                'source $::env(ENGINE_TOOL_ROOT)/partition220.tcl\nexport_die_lists220 $export_py $def_file $list_dir')
            text = schedule24.rewrite(text, os.environ['ENGINE_V24_SCHEDULE_MODE'])
        if 'ENGINE_V26_TAIL_MODE' in os.environ:
            if name == 'global_route_die_by_die.tcl':
                text=tail26.rewrite_parent(text,os.environ['ENGINE_V26_TAIL_MODE'])
            elif name == 'finalize_die_by_die_grt.tcl':
                text=tail26.rewrite_finalizer(text,os.environ['ENGINE_V26_TAIL_MODE'])
        if name == 'global_route_die_by_die.tcl' and 'ENGINE_V28_CHECK_SCHEDULE' in os.environ:
            text=check28.instrument(text)
            if 'ENGINE_V29_CHECK_DISPATCH' in os.environ:
                text=check29.instrument(text)
        if name == 'finalize_die_by_die_grt.tcl' and 'ENGINE_V30_GUIDE_PARSE_MODE' in os.environ:
            mode30 = os.environ['ENGINE_V30_GUIDE_PARSE_MODE']
            c.require(mode30 in ('legacy','fast'), 'Unknown guide importer mode')
            text = 'set ::env(ENGINE_V30_IMPORT_PROFILE) [file join $::env(CAL_DIAG) import30.tsv]\n'+text
        if name=='global_route_die_by_die.tcl':
            import m2_entry136
            c.require(os.environ.get('ENGINE_V129_M2')=='0.75' and os.environ.get('ENGINE_V139_REGION')=='pin' and os.environ.get('ENGINE_V180_ADAPTIVE')=='wire_pressure','Missing uniform adaptive resource policy')
            text=m2_entry136.rewrite(text)
        with p.open('w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        proof[name] = dict(before=old, after=c.sha(p))
        if name == 'global_route_die_by_die.tcl':
            c.dump(Path(os.environ['CAL_DIAG'])/'fused_import_patch.json',dict(mode=mode,
                before=old,after=c.sha(p),helper_sha256=c.sha(c.HERE/'fused_load23.tcl'),
                pinned_load_cts_sha256=c.sha(c.HERE/'reference_flow/load_cts.tcl'),
                pinned_load_design_sha256=c.sha(c.HERE/'reference_flow/load.tcl')))
            c.dump(Path(os.environ['CAL_DIAG'])/'schedule24_patch.json',dict(mode=os.environ['ENGINE_V24_SCHEDULE_MODE'],
                after=c.sha(p),helper_sha256=c.sha(c.HERE/'schedule24.tcl')))
    c.dump(Path(os.environ['CAL_DIAG'])/'flow_timing_patch.json', proof)
    if 'ENGINE_V26_TAIL_MODE' in os.environ:
        c.dump(Path(os.environ['CAL_DIAG'])/'tail26_patch.json',dict(mode=os.environ['ENGINE_V26_TAIL_MODE'],
            helper_sha256=c.sha(c.HERE/'tail26.tcl'),installed={k:v['after'] for k,v in proof.items()
                if k in ('global_route_die_by_die.tcl','finalize_die_by_die_grt.tcl')}))


def main():
    if sys.argv[1] == 'prepare':
        prepare()
    elif sys.argv[1] == 'timed':
        label, args = sys.argv[2], sys.argv[3:]
        c.run(args, Path(os.environ['CAL_DIAG'])/(label+'.log'),
              int(os.environ['ENGINE_ROUTE_TIMEOUT']), env=dict(os.environ), cwd=os.getcwd())
    elif sys.argv[1] == 'finish':
        output, results = Path(os.environ['CAL_OUTPUT']), Path(os.environ['RESULTS_DIR'])
        for name in ('5_1_grt.odb', 'route.guide'):
            c.require((results/name).stat().st_size > 0, 'Empty GRT output: '+name)
            shutil.copyfile(results/name, output/name)
        shutil.copytree(results/'die_net_lists', output/'die_net_lists')
        for die in ('bottom','upper'):
            shutil.copyfile(results/('route_'+die+'.guide'), output/('route_'+die+'.guide'))
        c.dump(output/'paths.json', {k:os.environ[k] for k in ('RESULTS_DIR','LOG_DIR','REPORTS_DIR')})
        for ext in ('.sh','.tcl','.gdb'):
            shutil.copyfile(Path(os.environ['CAL_FLOW_ROOT'])/('vars'+ext), Path(os.environ['CAL_DIAG'])/('vars.recorded'+ext))
    else:
        raise ValueError('Unknown route subcommand')


if __name__ == '__main__':
    main()
