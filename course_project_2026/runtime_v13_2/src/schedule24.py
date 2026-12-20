"""Independent die scheduling, explicit CPU allocation and unchanged-byte admission."""
import copy
from pathlib import Path
import statistics
import common as c
import direct_grt
import fused23
import finalize_results

ROLES=('control','overlap')
SCRIPTS=direct_grt.SCRIPTS[1:]
UPPER='''route_pass_subprocess $list_dir/upper_2d.txt \\
  $::env(RESULTS_DIR)/route_upper.guide $top_min $top_max upper'''
BOTTOM='''engine_span global_route_bottom {global_route -guide_file $::env(RESULTS_DIR)/route_bottom.guide \\
  -congestion_report_file $::env(REPORTS_DIR)/congestion_bottom.rpt \\
  {*}$grt_args}'''
EXEC='engine_span upper_subprocess {exec [openroad_exe] -exit -no_init $pass_script > $log_file 2>&1}'


def threads(mode,budget):
    c.require(mode in ROLES and budget in (2,4,8,16,32),'Unsupported scheduling mode/budget')
    return {'global_route.tcl':budget if mode=='control' else budget-1,
            'global_route_single_pass.tcl':budget if mode=='control' else 1,
            'finalize_die_by_die_grt.tcl':budget}


def launch_environment(args,env):
    result=dict(env)
    mode=env['ENGINE_V24_SCHEDULE_MODE'];budget=int(env['ENGINE_V24_THREAD_BUDGET'])
    policy=threads(mode,budget);script=[Path(x).name for x in args if x.endswith('.tcl')]
    c.require(len(script)==1 and script[0] in policy,'Unexpected V24 process')
    count=policy[script[0]]
    result.update(CAL_THREADS=str(count),NUM_CORES=str(count),OMP_NUM_THREADS=str(count),
        ENGINE_V6_WORKERS=str(batch_workers(count)))
    return result


def batch_workers(count):
    # Frozen V12 kernel accepts only 1/8/32. Keep the pool within this
    # process's CPU allocation without recompiling or oversubscribing.
    c.require(count>=1,'Empty per-process CPU budget')
    return 8 if count>=8 else 1


def rewrite(text,mode):
    threads(mode,8)
    for a in (UPPER,BOTTOM,EXEC):c.require(text.count(a)==1,'Unknown scheduling anchor: '+a[:100])
    text='source $::env(ENGINE_TOOL_ROOT)/schedule24.tcl\n'+text
    text=text.replace(EXEC,'''if {$::env(ENGINE_V24_SCHEDULE_MODE) eq {overlap}} {
    schedule24::spawn [list [openroad_exe] -exit -no_init $pass_script] $log_file
  } else {
    schedule24::mark upper_serial_begin
    '''+EXEC+'''
    schedule24::mark upper_serial_end
  }''')
    text=text.replace(UPPER,'''if {$::env(ENGINE_V24_SCHEDULE_MODE) eq {overlap}} {
  engine_span upper_subprocess {schedule24::join}
} else {
  '''+UPPER+'''
}''')
    text=text.replace(BOTTOM,'''if {$::env(ENGINE_V24_SCHEDULE_MODE) eq {overlap}} {
  '''+UPPER+'''
}
schedule24::bottom {'''+BOTTOM+'}')
    text=text.replace('engine_span merge_guides {exec python3 {*}$cmd}',
        'schedule24::mark merge_begin\n  engine_span merge_guides {exec python3 {*}$cmd}')
    text=text.replace('engine_span finalize_subprocess {exec [openroad_exe]',
        'schedule24::mark finalize_begin\n  engine_span finalize_subprocess {exec [openroad_exe]')
    return text


def contract(reference,current,mode,budget,output):
    expected=copy.deepcopy(reference)
    c.require(set(expected)==set(direct_grt.SCRIPTS),'Unknown frozen command set')
    expected.pop('load_cts.tcl')
    for name,count in threads(mode,budget).items():
        for key in ('CAL_THREADS','NUM_CORES'):
            c.require(expected[name]['fields'][key]=='32','Unknown frozen thread record')
            expected[name]['fields'][key]=str(count)
    return direct_grt.compare(expected,current,output)


def paired_contract(left,right,budget,output):
    expected=copy.deepcopy(left);a=threads('control',budget);b=threads('overlap',budget)
    c.require(set(left)==set(right)==set(SCRIPTS),'Missing scheduling process')
    for name,count in b.items():
        for key in ('CAL_THREADS','NUM_CORES'):
            c.require(expected[name]['fields'][key]==str(a[name]),'Invalid control thread allocation')
            expected[name]['fields'][key]=str(count)
    return direct_grt.compare(expected,right,output)


def proof(root,row,mode,budget):
    root=Path(root);policy=threads(mode,budget)
    processes=[c.read(p) for p in (root/'diagnostics/processes').glob('*.json')]
    c.require(sorted(p['script'] for p in processes)==sorted(SCRIPTS),'Incomplete actual process set')
    launch={}
    for p in processes:
        name=p['script'];n=policy[name];launch[name]=p['launch_unix_seconds']
        c.require(p.get('schedule_mode')==mode and p.get('thread_budget')==str(budget) and p.get('import_mode')=='fused',
            'Actual schedule/import mode differs')
        c.require(p['fields']['NUM_CORES']==p['fields']['CAL_THREADS']==p['actual_OMP_NUM_THREADS']==str(n) and
            p['actual_batch_workers']==str(batch_workers(n)),'Actual per-process CPU allocation differs')
    patch=c.read(root/'diagnostics/schedule24_patch.json')
    live=root/'work/flow/scripts_3D/global_route_die_by_die.tcl'
    c.require(patch['mode']==mode and patch['after']==c.sha(live) and patch['helper_sha256']==c.sha(c.HERE/'schedule24.tcl'),
        'Live scheduler patch differs')
    pairs=[]
    for line in (root/'diagnostics/schedule24.tsv').read_text('utf-8').splitlines():
        event,micros=line.split('\t');pairs.append((event,int(micros)))
    events=dict(pairs);c.require(len(events)==len(pairs),'Duplicate schedule event')
    order=(['upper_spawn_begin','upper_spawn_end','bottom_begin','bottom_end','upper_join_begin','upper_join_end','merge_begin','finalize_begin']
        if mode=='overlap' else ['bottom_begin','bottom_end','upper_serial_begin','upper_serial_end','merge_begin','finalize_begin'])
    c.require([name for name,_ in pairs]==order,'Unexpected die scheduling/barrier order: '+repr(pairs))
    c.require(all(events[a]<=events[b] for a,b in zip(order,order[1:])),'Non-monotone schedule clock')
    upper_started_before_bottom_end=launch['global_route_single_pass.tcl']*1e6 < events['bottom_end']
    c.require(upper_started_before_bottom_end==(mode=='overlap'),'Upper actual process start did not match schedule')
    c.require(launch['finalize_die_by_die_grt.tcl']*1e6>=events['finalize_begin'],'Finalizer launched before its barrier')
    labels=[s['label'] for s in row['profile_spans']]
    c.require(labels.count('upper_subprocess')==1 and labels.count('upper_spawn')==int(mode=='overlap'),
        'Unexpected spawn/join profiling spans')
    c.require('load_cts' not in row['stages'],'Both modes must use V23 fused import')
    paths=c.read(root/'submission_output/paths.json')
    log=(Path(paths['LOG_DIR'])/'5_1_grt.log').read_text('utf-8',errors='replace')
    marker='ENGINE_V23_FUSED_IMPORT: original_DEF=1 separate_load_cts=0 bottom_read_db=0 checkpoint_written=1'
    c.require(log.count(marker)==1,'Fresh original DEF import marker missing/duplicated')
    imported=[s for s in row['profile_spans'] if s['label'] in fused23.SPANS]
    c.require(sorted(s['label'] for s in imported)==sorted(fused23.SPANS) and all(s['return_code']==0 for s in imported),
        'Inline import initialization operation set differs')
    c.require(c.read(root/'diagnostics/fused_import_patch.json')['helper_sha256']==c.sha(c.HERE/'fused_load23.tcl'),
        'Fused import helper changed')
    return dict(mode=mode,total_CPU_budget=budget,per_process_threads=policy,
        maximum_concurrent_routing_threads=budget,upper_and_bottom_independent=True,
        per_process_batch_workers={k:batch_workers(n) for k,n in policy.items()},
        upper_started_before_bottom_end=upper_started_before_bottom_end,child_completion_barrier_verified=True,
        merge_and_finalizer_after_join=True,events=events,
        note='upper_subprocess span measures join wait in overlap, whole upper child in control; do not compare them as identical work')


def timings(rounds):
    good=[rd for rd in rounds if all(rd['arms'].get(k,{}).get('status')=='success' and
        rd['arms'][k].get('equivalence',{}).get('equivalent') for k in ROLES) and
        rd.get('full_configuration_comparison',{}).get('equal') and rd.get('live_guide_check_comparison',{}).get('equal')]
    result=finalize_results.timings(good,'overlap')
    for p in result['pairs']:p['saved_seconds']=p['control_entry']-p['trial_entry']
    if good:result['median_paired_saved_seconds']=statistics.median(p['saved_seconds'] for p in result['pairs'])
    return result
