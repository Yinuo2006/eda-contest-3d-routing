"""Launch exactly the pinned do-5_1_grt recipe after fresh make-vars expansion."""
import os
from pathlib import Path
import sys
import time
import common as c

SCRIPTS=('load_cts.tcl','global_route.tcl','global_route_single_pass.tcl','finalize_die_by_die_grt.tcl')
FIELDS=('DESIGN_NAME','PLATFORM','FLOW_HOME','DESIGN_CONFIG','FLOW_VARIANT','WORK_HOME',
        'SCRIPTS_DIR','UTILS_DIR','PLATFORM_DIR','RESULTS_DIR','LOG_DIR','REPORTS_DIR',
        'TECH_LEF','SC_LEF','ADDITIONAL_LEFS','LIB_FILES','LIB_FILES_CORNER','DONT_USE_CELLS',
        'FASTROUTE_TCL','GRT_PREPARE_TCL','GLOBAL_ROUTE_ARGS','GLOBAL_ROUTING_LAYER_ADJUSTMENT',
        'MACRO_EXTENSION','BOTTOM_DIE_MIN_LAYER','BOTTOM_DIE_MAX_LAYER',
        'CLOCK_PERIOD','CLOCK_PORT','SDC_FILE','RCX_RULES',
        'UPPER_DIE_MIN_LAYER','UPPER_DIE_MAX_LAYER','IDEAL_CLOCK','NUM_CORES',
        'VALIDATE_DIE_GUIDES','DIE_GUIDE_MAX_CC_RECTS','CAL_THREADS','OPENROAD_EXE',
        'GRT_PASS_NET_LIST','GRT_PASS_GUIDE_OUT','GRT_PASS_MIN_LAYER','GRT_PASS_MAX_LAYER')

# These are single filesystem paths, not arbitrary strings or Tcl lists.
# Resolve on the guest AFTER routing so even output files must now exist.
PATH_FIELDS=('WORK_HOME','RESULTS_DIR','LOG_DIR','REPORTS_DIR',
             'GRT_PASS_NET_LIST','GRT_PASS_GUIDE_OUT')
LIST_FIELDS=('ADDITIONAL_LEFS','LIB_FILES')


def validate(flow):
    ref=c.read(c.HERE/'reference_direct_v9.json')
    c.require(c.sha(Path(flow)/'Makefile')==ref['makefile_sha256'],
              'Makefile differs; direct recipe not allowed')
    return dict(makefile_sha256=ref['makefile_sha256'],target='do-5_1_grt',
                dependencies_checked_by_target=False,phony_direct_step=True)


def plan(env):
    flow=Path(env['CAL_FLOW_ROOT']).resolve(strict=True);validate(flow)
    c.require(env.get('OR_ARGS','').strip()=='' and env.get('OPENROAD_ARGS','').strip()=='-no_init',
              'Direct recipe only supports pinned -no_init; unknown OR_ARGS/OPENROAD_ARGS')
    c.require(Path(env['SCRIPTS_DIR']).resolve(strict=True)==flow/'scripts','Unexpected scripts root')
    c.require(env['GLOBAL_ROUTE_ARGS']=='-allow_congestion -verbose -congestion_iterations 2',
              'Direct recipe routing arguments changed')
    c.require(env['GLOBAL_ROUTING_LAYER_ADJUSTMENT']=='0.5' and env.get('GRT_PREPARE_TCL','')=='',
              'Direct recipe unexpected routing overrides')
    work=Path(env['CAL_RUN_WORK']).resolve(strict=True)
    for key in ('RESULTS_DIR','LOG_DIR','REPORTS_DIR'):
        path=Path(env[key]).resolve(strict=True)
        c.require(work in path.parents,'Direct output escapes fresh arm: '+key)
    log=Path(env['LOG_DIR'])/'5_1_grt.tmp.log'
    return [env['OPENROAD_EXE'],'-exit','-no_init',str(flow/'scripts/global_route.tcl'),
            '-metrics',str(Path(env['LOG_DIR'])/'5_1_grt.json')],log


def run(env):
    args,log=plan(env)
    result=c.run(args,log,int(env['ENGINE_ROUTE_TIMEOUT']),env=dict(env),cwd=env['CAL_FLOW_ROOT'])
    final=log.with_name('5_1_grt.log')
    c.require(not final.exists(),'GRT final log already exists')
    log.rename(final)
    result['final_log']=str(final)
    c.dump(Path(env['CAL_DIAG'])/'direct_recipe.json',result)
    print('ENGINE_V9_DIRECT: pinned do-5_1_grt command completed; all Tcl routing/checks retained',flush=True)
    return 0


def process_record(args,env):
    scripts=[Path(x).name for x in args if x.endswith('.tcl')]
    c.require(len(scripts)==1 and scripts[0] in SCRIPTS,'Unknown OpenROAD launch script: '+repr(scripts))
    script=scripts[0]
    root=Path(env['CAL_DIAG'])/'processes';root.mkdir(exist_ok=True)
    c.dump(root/(script+'.json'),dict(script=script,args=args,
             fields={key:env[key] for key in FIELDS if key in env},
             queue_mode=env.get("ENGINE_V10_QUEUE"),
             heuristic_weight=env.get("ENGINE_V11_WEIGHT"),
             cache73_mode=env.get("ENGINE_V73_CACHE"),batch37_nets=env.get("ENGINE_V37_BATCH_NETS"),detour43_mode=env.get("ENGINE_V43_DETOUR"),sweep62_mode=env.get("ENGINE_V62_SWEEP"),resource69_mode=env.get("ENGINE_V69_COST"),select36_mode=env.get("ENGINE_V36_MODE"),pattern_mode=env.get("ENGINE_V12_MODE"),maze_budget=env.get("ENGINE_V12_MAZE_BUDGET"),
             finalize_mode=env.get("ENGINE_V14_FINALIZE_MODE"),
             bootstrap_mode=env.get("ENGINE_V15_BOOTSTRAP_MODE"),
             makehome_mode=env.get("ENGINE_V16_MAKEHOME_MODE"),
             serialization_mode=env.get("ENGINE_V17_VARS_MODE"),
             validation_mode=env.get("ENGINE_V19_CHECK_MODE"),
             dont_write_bytecode=env.get("PYTHONDONTWRITEBYTECODE"),
             import_mode=env.get("ENGINE_V23_IMPORT_MODE"),
             schedule_mode=env.get('ENGINE_V24_SCHEDULE_MODE'),thread_budget=env.get('ENGINE_V24_THREAD_BUDGET'),
             tail_mode=env.get('ENGINE_V26_TAIL_MODE'),tail_finalizer=env.get('ENGINE_V26_FINALIZER'),
             actual_OMP_NUM_THREADS=env.get('OMP_NUM_THREADS'),actual_batch_workers=env.get('ENGINE_V6_WORKERS'),
             launch_unix_seconds=time.time()))


def contract(folder,arm,expected_scripts=SCRIPTS):
    root=Path(folder);arm=Path(arm).resolve(strict=True)
    rows={};raw={};changes=[]
    def normalize(value):
        return value.replace(str(arm),'<ARM>').replace(arm.as_posix(),'<ARM>')
    def path_value(value,location):
        p=Path(value)
        c.require(p.is_absolute(),'Expected absolute process path: '+location)
        resolved=p.resolve(strict=True)
        c.require(resolved==arm or arm in resolved.parents,
                  'Process path escapes fresh arm: '+location)
        result=normalize(resolved.as_posix())
        if normalize(value)!=result:
            changes.append(dict(location=location,kind='existing_realpath',
                                before=normalize(value),after=result))
        return result
    def list_value(value,location):
        trimmed=value.rstrip(' \t\r\n')
        if trimmed!=value:
            # Reject escaped/quoted list syntax rather than guessing whether
            # whitespace is part of an element. Pinned flow uses plain paths.
            c.require(not any(x in value for x in ('\\','{','}','"')),
                      'Unsupported Tcl list syntax for trailing-space equivalence: '+location)
            changes.append(dict(location=location,kind='plain_tcl_list_trailing_whitespace',
                                before=normalize(value),after=normalize(trimmed)))
        return normalize(trimmed)
    for p in sorted(root.glob('*.json')):
        row=c.read(p)
        script=row['script']
        c.require(script in SCRIPTS and script not in rows,'Unknown/duplicate process launch: '+script)
        raw[script]=dict(args=[normalize(x) for x in row['args']],
                         fields={k:normalize(v) for k,v in row['fields'].items()})
        args=[]
        for i,value in enumerate(row['args']):
            if value.endswith('.tcl') or (i>0 and row['args'][i-1]=='-metrics'):
                args.append(path_value(value,script+'/args/'+str(i)))
            else:args.append(normalize(value))
        fields={}
        for key,value in row['fields'].items():
            location=script+'/fields/'+key
            if key in PATH_FIELDS:fields[key]=path_value(value,location)
            elif key in LIST_FIELDS:fields[key]=list_value(value,location)
            else:fields[key]=normalize(value)
        rows[script]=dict(args=args,fields=fields)
    c.require(set(rows)==set(expected_scripts),'Incomplete/duplicate process launch evidence')
    c.dump(root.parent/'process_contract.json',dict(
        schema_version=1,raw=raw,canonical=rows,transformations=changes,
        path_policy='absolute existing realpath within this fresh arm',
        list_policy='only trailing whitespace of unquoted/unescaped Tcl lists; preserve order and internal bytes'))
    return rows


def differences(left,right,prefix=''):
    if isinstance(left,dict) and isinstance(right,dict):
        result=[]
        for key in sorted(set(left)|set(right)):
            location=prefix+'/'+str(key)
            if key not in left or key not in right:
                result.append(dict(location=location,control=left.get(key),direct=right.get(key),
                                   control_present=key in left,direct_present=key in right))
            else:result.extend(differences(left[key],right[key],location))
        return result
    return [] if left==right else [dict(location=prefix,control=left,direct=right)]


def compare(left,right,output):
    delta=differences(left,right)
    result=dict(equal=not delta,difference_count=len(delta),differences=delta)
    # Always persist evidence BEFORE failing, including mismatched actual values.
    c.dump(output,result)
    c.require(not delta,'GRT process command/selected environment contract differs: '+
              ', '.join(x['location'] for x in delta[:6])+'; see '+str(output))
    return result


if __name__=='__main__':
    if sys.argv[1]=='run':sys.exit(run(os.environ))
    elif sys.argv[1]=='launch':
        args=sys.argv[2:]
        if 'ENGINE_V26_TAIL_MODE' in os.environ:
            import tail26
            os.environ.update(tail26.launch_environment(args,os.environ))
        elif 'ENGINE_V24_SCHEDULE_MODE' in os.environ:
            import schedule24
            os.environ.update(schedule24.launch_environment(args,os.environ))
        process_record(args,os.environ)
        # Same executable/threads as the old shell wrapper, replace this process.
        binary=os.environ['CAL_REAL_OPENROAD']
        os.execv(binary,[binary,'-threads',os.environ['CAL_THREADS']]+args)
    else:raise ValueError('Unknown direct entry subcommand')
