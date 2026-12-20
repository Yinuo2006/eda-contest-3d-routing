#!/usr/bin/env python3
"""Case-independent raw-input GRT entry; no historical paths or case tuning."""
import argparse,os,re,sys,time,traceback
from pathlib import Path
sys.dont_write_bytecode=True
import common as c
import policy_env as select36

def environment(o,inp,pdk,out,binary):
    # Do not inherit stale experiment switches or previous flow locations.
    env={k:v for k,v in os.environ.items() if k in ('PATH','LANG','LC_ALL','LC_CTYPE','TZ','TMPDIR')}
    env.update(HOME='/tmp',CONTEST_ROOT=str(out),WORK_ROOT=str(out/'work'),
        QT_QPA_PLATFORM='offscreen',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
        ENGINE_TOOL_ROOT=str(c.HERE),ENGINE_NAME='fastroute',ENGINE_PROFILE_DIRECTORY=str(out/'diagnostics/profile'),
        ENGINE_ROUTE_TIMEOUT=str(o.timeout),BASELINE_FLOW_SOURCE='image',
        EVALUATOR_FIXED_OPEN3D_ROOT='/opt/contest/evaluator-flow/OpenROAD-3D',
        BASELINE_ROOT=str(out/'unused-baseline'),MATERIALIZED_OPEN3D=str(out/'unused-materialized'),
        PUBLIC_OPENROAD_EXE=str(binary),CAL_REAL_OPENROAD=str(binary),CAL_RUN_WORK=str(out/'work'),
        CAL_DIAG=str(out/'diagnostics'),CAL_OUTPUT=str(out),CAL_CASE=inp.parent.name,
        CAL_INPUT=str(inp),CAL_PLATFORM=str(pdk),CAL_THREADS='8',
        CAL_VARIANT='grt_engine_v1_3_'+inp.parent.name+'_fastroute')
    # Policy is chosen explicitly and globally; input names never affect it.
    c.require(o.policy=='far8','This package exposes one globally fixed far8 policy')
    env.update(select36.environment(out,8,'control'))
    env['ENGINE_V27_PROFILE_PATH']=str(out/'diagnostics/defcheck27_profile.jsonl')
    env['ENGINE_V129_M2']='0.75'
    env['ENGINE_V139_REGION']='pin'
    env['ENGINE_V180_ADAPTIVE']='wire_pressure'
    env['ENGINE_V220_PARTITION']='native'
    env['ENGINE_SMALL_TREE257']='cap64'
    env['ENGINE_CONE261']='safe'
    env.update(ENGINE_V90_MLS='return8',ENGINE_V117_BATCH_GUARD='on',ENGINE_V110_CRITICAL='off',ENGINE_V105_MEMO='on',
      ENGINE_V172_TOP='16',ENGINE_V192_NATIVE='on',ENGINE_V200_LAZY='on',ENGINE_V196_REACH='2',ENGINE_V196_BUDGET='1',
      ENGINE_V203_GEOMETRY='portfolio',ENGINE_V203_LIBRARY=str(c.HERE/'native_lib/planner226.so'),ENGINE_V205_SNAPSHOT='on',ENGINE_V214_CLOSURE='on')
    return env

def run(o):
    start=time.monotonic();inp=o.input_dir.resolve(strict=True);pdk=o.platform_dir.resolve(strict=True)
    binary=o.binary.resolve(strict=True);out=o.output_dir.resolve()
    c.require(o.threads>=8,'This measured policy needs an eight-CPU allocation')
    c.require(inp.name=='grt_input' and re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*',inp.parent.name),'Invalid input directory')
    for name in ('4_1_cts.def','4_cts.sdc'):c.require((inp/name).is_file(),'Missing '+name)
    for protected in (inp.parent,pdk,c.HERE,binary.parent):
        c.require(out!=protected and out not in protected.parents and protected not in out.parents,'Output overlaps input/program')
    c.require(not out.exists() or not any(out.iterdir()),'Output must be new or empty')
    out.mkdir(parents=True,exist_ok=True)
    for name in ('work','diagnostics','diagnostics/profile','capacity','stages','batch'):(out/name).mkdir()
    r=dict(version=74,status='failed',policy=o.policy,case=inp.parent.name,
        history_used=False,case_specific_policy=False,requested_CPU_budget=o.threads,actual_CPU_budget=8,
        DRT_calls=0,evaluator_calls=0,website_upload=False)
    try:
        env=environment(o,inp,pdk,out,binary)
        r['route']=c.run(['/bin/bash',str(c.HERE/'route.sh')],out/'route_entry.log',o.timeout,env,str(out))
        c.require((out/'5_1_grt.odb').stat().st_size>0 and (out/'route.guide').stat().st_size>0,'Empty output')
        # In-flow original guide/DEF/layer checks are mandatory. This evidence
        # rejects an accidentally supplied stock executable lacking our kernel.
        paths=c.read(out/'paths.json');text=(Path(paths['LOG_DIR'])/'5_1_grt.log').read_text('utf8',errors='replace')
        c.require('ENGINE_V12_' in text,'Supplied binary does not expose the measured pattern kernel')
        evidence={}
        for filename in ('5_1_grt.log','grt_pass_upper.log'):
            log=(Path(paths['LOG_DIR'])/filename).read_text('utf8',errors='replace')
            c.require(re.findall(r'^ENGINE_V39_POLICY mode=(\w+)$',log,re.M)==['all'],'Actual retry policy differs')
            policies=re.findall(r'^ENGINE_V12_POLICY mode=(\w+) budget=(\d+)$',log,re.M)
            c.require(all(x==('pattern','512') for x in policies),'Unexpected search policy')
            detours=re.findall(r'^ENGINE_V43_DETOUR mode=(\w+)$',log,re.M)
            c.require(detours==['far']*len(policies),'Actual exterior detour policy differs')
            evidence[filename]=dict(retry='all',detour='far',search='pattern',calls=len(policies))
        r['actual_policy_evidence']=evidence
        import m2_entry136
        r['M2_reservation_evidence']=m2_entry136.verify(out)
        import csv
        with (out/'diagnostics/partition220.tsv').open() as f:partition,=list(csv.DictReader(f,delimiter='\t'))
        c.require(partition['requested']=='native' and partition['actual'] in ('native','legacy') and partition['immutable_DB']=='1' and partition['GRT_policy_changed']=='0','Native partition proof missing or invalid')
        r['partition220']=partition
        gate_files=sorted((out/'diagnostics').glob('native_cone261_*.tsv'))
        c.require(len(gate_files)==2,'Native tree gate evidence missing')
        gates=[]
        for path in gate_files:
            with path.open() as f:gate,=list(csv.DictReader(f,delimiter='\t'))
            c.require(gate['mode']=='safe' and gate['root_census_complete']=='1' and gate['STA_queries']=='0' and gate['design_writes']=='0','Invalid current-input structural gate')
            gates.append(gate)
        c.require(gates[0]['whole_design_PD_fallback']==gates[1]['whole_design_PD_fallback'],'Die tree decisions differ')
        import strict_mls270
        r['strict_mls']=strict_mls270.collect(out/'diagnostics',paths['RESULTS_DIR'],env['ENGINE_V203_LIBRARY'])
        r['tree_gate']=dict(policy='signal_structure_risk',case_names_used=False,history_used=False,new_HBTs=r['strict_mls']['added_HBTs'],evidence=gates)
        ranked_path=out/'diagnostics/port269.tsv'
        if ranked_path.is_file():
            with ranked_path.open() as f:ranked,=list(csv.DictReader(f,delimiter='\t'))
            c.require(ranked['selection_policy']=='ranked_input_priority' and ranked['STA_Path_queries']==ranked['history_used']==ranked['design_writes']=='0','Actual ranked admission proof invalid')
            c.require(int(ranked['planning_family_budget'])==1 and int(ranked['selected_roots'])==min(4,int(ranked['port_fed_nets'])+int(ranked['registered_fallback_roots'])),'Ranked family budget differs')
            r['ranked_root320']={k:(v if k=='selection_policy' else int(v)) for k,v in ranked.items()}
        else:r['ranked_root320']=dict(selected_roots=0,selection_policy='preflight_protected_fallback')
        closure_file=out/'diagnostics/closure214.tsv.stats.tsv'
        if closure_file.is_file():
            with closure_file.open() as stream:closure,=list(csv.DictReader(stream,delimiter='\t'))
            c.require(int(closure['root_limit'])==65536 and int(closure['global_limit'])==4000000 and int(closure['visited'])<=4000001,'Native closure budget differs')
            r['closure348']={k:int(v) for k,v in closure.items()}
        import pipeline386
        r['pipeline386']=pipeline386.collect(out)
        r['submission_version']=13
        r['candidate_policy']='bounded_complete_original_2D_roots'

        c.write(out/'submission.env','CONTEST_API_VERSION=1\nCASE='+inp.parent.name+'\nFLOW_VARIANT='+env['CAL_VARIANT']+'\n')
        r.update(status='success',binary_sha256=c.sha(binary),ODB_sha256=c.sha(out/'5_1_grt.odb'),
                 guide_sha256=c.sha(out/'route.guide'))
    except Exception as exc:
        r['error']=type(exc).__name__+': '+str(exc);c.write(out/'entry_traceback.txt',traceback.format_exc())
    r['entry_wall_seconds']=time.monotonic()-start;c.dump(out/'entry_record74.json',r)
    print('GENERAL_GRT74',r['case'],r['policy'],r['status'],r['entry_wall_seconds'],flush=True)
    return 0 if r['status']=='success' else 1

def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input_dir',type=Path);p.add_argument('platform_dir',type=Path);p.add_argument('output_dir',type=Path)
    p.add_argument('threads',type=int,nargs='?',default=8)
    p.add_argument('--binary',type=Path,required=True,help='Compatible compiled experimental GRT binary')
    p.add_argument('--policy',choices=('far8',),default='far8')
    p.add_argument('--timeout',type=int,default=1800)
    return p
if __name__=='__main__':sys.exit(run(parser().parse_args()))
