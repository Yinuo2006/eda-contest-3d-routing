"""Overlap finalizer initialization with unchanged guide checks, behind a gate."""
import copy
from pathlib import Path
import statistics
import common as c
import direct_grt
import fused23
import finalize_results

ROLES=('control','serial6','preload6')
COMPARISONS=(('finalizer_threads','control','serial6'),('preload','serial6','preload6'),
             ('combined','control','preload6'))
SCRIPTS=direct_grt.SCRIPTS[1:]
VALIDATE='engine_span guide_validation {validate_merged_guides_if_enabled $::env(RESULTS_DIR)}'
FINALIZE='engine_span finalize_subprocess {exec [openroad_exe] -exit -no_init $script > $log_file 2>&1}'


def threads(mode,budget):
    c.require(mode in ROLES and budget==8,'V26 requires one fixed eight-CPU allocation')
    return {'global_route.tcl':7,'global_route_single_pass.tcl':1,
            'finalize_die_by_die_grt.tcl':8 if mode=='control' else 6}


def workers(mode,budget):
    return {k:8 if n==8 else 1 for k,n in threads(mode,budget).items()}


def order(n):
    c.require(n in (1,2,3),'Unknown round')
    return (ROLES,ROLES[::-1],('serial6','preload6','control'))[n-1]


def launch_environment(args,env):
    result=dict(env);mode=env['ENGINE_V26_TAIL_MODE'];budget=int(env['ENGINE_V24_THREAD_BUDGET'])
    policy=threads(mode,budget);script=[Path(x).name for x in args if x.endswith('.tcl')]
    c.require(len(script)==1 and script[0] in policy,'Unexpected V26 process')
    count=policy[script[0]]
    result.update(CAL_THREADS=str(count),NUM_CORES=str(count),OMP_NUM_THREADS=str(count),
        ENGINE_V6_WORKERS=str(workers(mode,budget)[script[0]]),
        ENGINE_V26_FINALIZER=str(int(script[0]=='finalize_die_by_die_grt.tcl')))
    return result


def rewrite_parent(text,mode):
    threads(mode,8)
    for a in (VALIDATE,FINALIZE):c.require(text.count(a)==1,'Unknown V26 parent anchor: '+a)
    text='source $::env(ENGINE_TOOL_ROOT)/tail26.tcl\n'+text
    text=text.replace(VALIDATE,'tail26::validate {'+VALIDATE+'}')
    return text.replace(FINALIZE,'''if {$::env(ENGINE_V26_TAIL_MODE) eq {preload6}} {
    engine_span finalize_subprocess {tail26::join}
  } else {
    '''+FINALIZE+'''
  }''')


def rewrite_finalizer(text,mode):
    threads(mode,8)
    anchor='engine_span load_design {load_design 4_cts.odb 4_cts.sdc "Finalize die-by-die global routing"}'
    write='engine_span finalize_write_db {write_db $::env(RESULTS_DIR)/5_1_grt.odb}'
    for a in (anchor,write):c.require(text.count(a)==1,'Unknown V26 finalizer anchor: '+a)
    result=('source $::env(ENGINE_TOOL_ROOT)/tail26.tcl\n'+text).replace(
        anchor,anchor+'\ntail26::await_gate').replace(write,'tail26::mark before_write_db\n'+write)
    if mode=='preload6':
        result=result.replace(anchor+'\ntail26::await_gate',anchor+'\ntail26::mark load_complete')
        imported='engine_span finalize_read_guides {read_guides $guide_file}'
        c.require(result.count(imported)==1,'Missing private guide import span')
        result=result.replace(imported,'tail26::mark before_read_guides\n'+imported+'\ntail26::await_gate')
    return result



def contract(reference,current,mode,budget,output):
    expected=copy.deepcopy(reference)
    c.require(set(expected)==set(direct_grt.SCRIPTS),'Unknown frozen command set')
    expected.pop('load_cts.tcl')
    for name,count in threads(mode,budget).items():
        for key in ('CAL_THREADS','NUM_CORES'):
            c.require(expected[name]['fields'][key]=='32','Unknown frozen thread record')
            expected[name]['fields'][key]=str(count)
    return direct_grt.compare(expected,current,output)


def paired_contract(left,right,budget,output,left_mode='control',right_mode='preload6'):
    expected=copy.deepcopy(left);a=threads(left_mode,budget);b=threads(right_mode,budget)
    c.require(set(left)==set(right)==set(SCRIPTS),'Missing tail process')
    for name,count in b.items():
        for key in ('CAL_THREADS','NUM_CORES'):
            c.require(expected[name]['fields'][key]==str(a[name]),'Invalid control thread allocation')
            expected[name]['fields'][key]=str(count)
    return direct_grt.compare(expected,right,output)


def events(path):
    rows=[(k,int(v)) for k,v in (x.split('\t') for x in Path(path).read_text('utf-8').splitlines())]
    c.require(len(rows)==len(dict(rows)),'Duplicate scheduling event: '+str(path))
    c.require(all(a[1]<=b[1] for a,b in zip(rows,rows[1:])),'Non-monotone event clock')
    return rows,dict(rows)


def proof(root,row,mode,budget):
    root=Path(root);diag=root/'diagnostics';policy=threads(mode,budget);preload=mode=='preload6'
    processes=[c.read(p) for p in (diag/'processes').glob('*.json')]
    c.require(sorted(p['script'] for p in processes)==sorted(SCRIPTS),'Incomplete actual process set')
    launch={}
    for p in processes:
        name=p['script'];n=policy[name];launch[name]=p['launch_unix_seconds']*1e6
        c.require(p.get('schedule_mode')=='overlap' and p.get('thread_budget')==str(budget) and
            p.get('import_mode')=='fused' and p.get('tail_mode')==mode and
            p.get('tail_finalizer')==str(int(name=='finalize_die_by_die_grt.tcl')),'Actual process mode differs')
        c.require(p['fields']['NUM_CORES']==p['fields']['CAL_THREADS']==p['actual_OMP_NUM_THREADS']==str(n) and
            p['actual_batch_workers']==str(workers(mode,budget)[name]),'Actual CPU allocation differs')
    patch=c.read(diag/'tail26_patch.json')
    c.require(patch['mode']==mode and patch['helper_sha256']==c.sha(c.HERE/'tail26.tcl'),'Tail helper differs')
    for script,h in patch['installed'].items():
        c.require(c.sha(root/'work/flow/scripts_3D'/script)==h,'Installed tail source differs')
    schedule,sd=events(diag/'schedule24.tsv')
    expected=['upper_spawn_begin','upper_spawn_end','bottom_begin','bottom_end','upper_join_begin','upper_join_end','merge_begin','finalize_begin']
    c.require([k for k,_ in schedule]==expected,'Die scheduling order differs')
    c.require(launch['global_route_single_pass.tcl']<sd['bottom_end'],'Upper routing did not overlap bottom')
    parent,pd=events(diag/'tail26_parent.tsv');child,cd=events(diag/'tail26_child.tsv')
    pe=(['spawn_begin','spawn_end','checks_begin','checks_end','gate_PASS','join_begin','join_end'] if preload else ['checks_begin','checks_end'])
    ce=(['load_complete','before_read_guides','import_complete','release_seen','publication_allowed','before_write_db'] if preload else ['load_complete','before_read_guides','before_write_db'])
    c.require([k for k,_ in parent]==pe and [k for k,_ in child]==ce,'Finalizer barrier event set differs')
    c.require(sd['merge_begin']<=pd['checks_begin']<=pd['checks_end']<=sd['finalize_begin'],'Checks/merge ordering differs')
    c.require(cd['before_write_db']>=pd['checks_end'] and cd['before_write_db']>=cd['before_read_guides'],
        'Final ODB write ran before successful original checks')
    if preload:
        c.require(pd['spawn_begin']<=launch['finalize_die_by_die_grt.tcl']<=pd['checks_end'],
            'Finalizer did not launch during validation')
        c.require(pd['gate_PASS']<=cd['release_seen'] and (diag/'tail26.gate').read_text().strip()=='PASS',
            'Missing successful atomic gate')
        c.require(not (diag/'tail26.gate.pending').exists(),'Unpublished gate remains')
    else:
        c.require(launch['finalize_die_by_die_grt.tcl']>=sd['finalize_begin'] and not (diag/'tail26.gate').exists(),
            'Serial finalizer started too early')
    labels=[s['label'] for s in row['profile_spans']]
    c.require(labels.count('upper_subprocess')==labels.count('upper_spawn')==1,'Die spawn/join count differs')
    c.require(labels.count('finalize_preload_spawn')==labels.count('finalize_gate_wait')==int(preload),'Tail call count differs')
    c.require('load_cts' not in row['stages'],'Fresh fused import required')
    logs=Path(c.read(root/'submission_output/paths.json')['LOG_DIR'])
    marker='ENGINE_V23_FUSED_IMPORT: original_DEF=1 separate_load_cts=0 bottom_read_db=0 checkpoint_written=1'
    c.require((logs/'5_1_grt.log').read_text('utf-8',errors='replace').count(marker)==1,'Fresh DEF marker missing')
    imported=[s for s in row['profile_spans'] if s['label'] in fused23.SPANS]
    c.require(sorted(s['label'] for s in imported)==sorted(fused23.SPANS) and all(s['return_code']==0 for s in imported),
        'Fresh import operation set differs')
    c.require(c.read(diag/'fused_import_patch.json')['helper_sha256']==c.sha(c.HERE/'fused_load23.tcl'),'Fused helper differs')
    return dict(mode=mode,total_CPU_budget=budget,per_process_threads=policy,per_process_batch_workers=workers(mode,budget),
        maximum_concurrent_routing_threads=8,maximum_finalizer_plus_checker_threads=8 if preload else policy['finalize_die_by_die_grt.tcl'],
        full_original_checks_retained=True,guide_import_and_write_after_checks=not preload,final_write_after_checks=True,private_import_overlapped=preload,atomic_gate_verified=preload,
        scheduling=sd,parent=pd,child=cd,load_before_checks_end_seconds=(pd['checks_end']-cd['load_complete'])/1e6,
        note='Private guide read may overlap checks; clock finalization and every final output write follow PASS')


def timings(rounds):
    result={}
    for label,left,right in COMPARISONS:
        good=[]
        for rd in rounds:
            valid=all(rd['arms'].get(k,{}).get('status')=='success' and
                rd['arms'][k].get('equivalence',{}).get('equivalent') for k in (left,right))
            valid=valid and all(rd.get('pair_checks',{}).get(k,{}).get('equal') for k in (left,right) if k!='control')
            if valid:good.append(dict(round=rd['round'],arms={'control':rd['arms'][left],right:rd['arms'][right]}))
        value=finalize_results.timings(good,right)
        value.update(left=left,right=right,only_changed_factor=label if label!='combined' else None)
        for p in value['pairs']:p['saved_seconds']=p['control_entry']-p['trial_entry']
        if good:
            value['median_paired_saved_seconds']=statistics.median(p['saved_seconds'] for p in value['pairs'])
            value['median_entry_seconds']={left:value['median_entry_seconds']['control'],right:value['median_entry_seconds'][right]}
            value['span_medians']={left:value['span_medians']['control'],right:value['span_medians'][right]}
        result[label]=value
    return result
