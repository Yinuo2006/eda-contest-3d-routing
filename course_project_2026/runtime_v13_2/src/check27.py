"""Strict DEF object selection, full diagnosis equivalence, and stage evidence."""
import dataclasses
import functools
import importlib.util
import json
import os
from pathlib import Path
import statistics
import sys
import common as c
import check_patch18
import finalize_results

ROLES=('control','selected')
SCRIPT='diagnose_guide_connectivity.py'
HELPER='mol_hbt_common.py'


def order(n):
    c.require(n in (1,2,3),'Unexpected round')
    return ROLES if n%2 else ROLES[::-1]


def helper_source(text):
    start=text.index('def parse_nets(');end=text.index('\n\ndef count_net_routing_terminals',start)
    section=text[start:end]
    c.require(section.count('nets.append(')==1 and section.count('current_pins.append(PinRef(inst=inst, pin=pin_name))')==2,'Unknown DEF record parser')
    section=section.replace('def parse_nets(def_path: Path) -> list[NetRecord]:','def parse_nets(def_path: Path, keep_net=None) -> list[NetRecord]:')
    section=section.replace('    in_nets = False\n','    in_nets = False\n    current_keep = True\n',1)
    a=section.index('        nets.append(');b=section.index('        current_name = None',a)
    section=section[:a]+'        if current_keep:\n'+''.join('    '+line if line.strip() else line for line in section[a:b].splitlines(keepends=True))+section[b:]
    section=section.replace('                current_name = header_match.group(1)\n','                current_name = header_match.group(1)\n                current_keep = keep_net is None or keep_net(current_name)\n')
    section=section.replace('                    current_pins.append(PinRef(inst=inst, pin=pin_name))','                    if current_keep:\n                        current_pins.append(PinRef(inst=inst, pin=pin_name))')
    section=section.replace('                current_pins.append(PinRef(inst=inst, pin=pin_name))\n\n    return nets',
        '                if current_keep:\n                    current_pins.append(PinRef(inst=inst, pin=pin_name))\n\n    return nets')
    # The same UTF-8 scan, headers, regex parsing and flush rules run on every net.
    # Only object allocation is conditional; selected raw lines/pin order remain exact.
    c.require(section.count('if current_keep:')==3,'Incomplete selected allocation patch')
    return text[:start]+section+text[end:]


PROFILE='''# V27 identical function-level timing in both arms; no execution tracing.
if os.environ.get("ENGINE_V27_PROFILE_PATH"):
    import functools as _f27
    import json as _j27
    import time as _t27
    def _wrap27(name, function):
        @_f27.wraps(function)
        def measured(*args, **kwargs):
            begin = _t27.perf_counter()
            code = 0
            count = None
            try:
                result = function(*args, **kwargs)
                count = len(result)
                return result
            except BaseException:
                code = 1
                raise
            finally:
                with open(os.environ["ENGINE_V27_PROFILE_PATH"], "a", encoding="utf-8") as stream:
                    stream.write(_j27.dumps(dict(label=name, seconds=_t27.perf_counter()-begin,
                        return_code=code, count=count))+"\\n")
        return measured
    for _name27 in ("parse_guides", "parse_components_multiline", "parse_nets",
                    "build_net_pins", "parse_grt_missing", "run_diagnosis"):
        globals()[_name27] = _wrap27(_name27, globals()[_name27])

'''


def diagnosis_source(text,mode):
    c.require(mode in ROLES,'Unknown V27 check mode')
    text=check_patch18.rewrite(text)
    if mode=='selected':
        pairs=[('    def_path: Path,\n) -> dict[str, list[tuple[str, int, int]]]:',
                '    def_path: Path, split_only: bool = False,\n) -> dict[str, list[tuple[str, int, int]]]:'),
               ('    for net in parse_nets(def_path):','    for net in parse_nets(def_path, keep_net=is_hbt_split_net if split_only else None):'),
               ('    net_pins = build_net_pins(def_path)','    net_pins = build_net_pins(def_path, split_only=split_only)')]
        for a,b in pairs:
            c.require(text.count(a)==1,'Unknown V27 diagnostic anchor: '+a);text=text.replace(a,b)
    if mode=='selected':
        anchor383='    nets: dict[str, list[GuideRect]] = defaultdict(list)\n'
        body383="    import sys as _s383\n    _s383.path.insert(0, os.environ['ENGINE_TOOL_ROOT'])\n    import guideparse383 as _g383\n    _fast383 = _g383.parse(guide_path, split_only, GuideRect)\n    if _fast383 is not None:\n        return _fast383\n"
        c.require(text.count(anchor383)==1,'Unknown guide fast-path anchor')
        text=text.replace(anchor383,body383+anchor383)
    a='if __name__ == "__main__":'
    c.require(text.count(a)==1,'Unknown diagnosis main')
    return text.replace(a,PROFILE+a)


def install(flow,diag,mode):
    flow=Path(flow);diag=Path(diag)
    # The ordinary layer checker and both geometric/strict predicates are unchanged.
    for name in (SCRIPT,HELPER):c.require(not (flow/'scripts_3D'/name).is_symlink(),'Need private checker source')
    wanted=diagnosis_source((c.HERE/'reference_checks'/SCRIPT).read_text('utf-8'),mode)
    (flow/'scripts_3D'/SCRIPT).write_text(wanted,encoding='utf-8',newline='\n')
    helper=(c.HERE/'reference_checks'/HELPER).read_text('utf-8')
    if mode=='selected':helper=helper_source(helper)
    (flow/'scripts_3D'/HELPER).write_text(helper,encoding='utf-8',newline='\n')
    record=dict(mode=mode,diagnosis_sha256=c.sha(flow/'scripts_3D'/SCRIPT),helper_sha256=c.sha(flow/'scripts_3D'/HELPER),
        full_DEF_scan=True,all_connection_regex_parsing=True,ordinary_layer_checker_unchanged=True)
    c.dump(diag/'defcheck27_patch.json',record)
    return record


def proof_sources(flow,diag,mode):
    flow=Path(flow);diag=Path(diag);record=c.read(diag/'defcheck27_patch.json')
    wanted=diagnosis_source((c.HERE/'reference_checks'/SCRIPT).read_text('utf-8'),mode).encode()
    helper=(c.HERE/'reference_checks'/HELPER).read_text('utf-8')
    if mode=='selected':helper=helper_source(helper)
    c.require(record['mode']==mode and (flow/'scripts_3D'/SCRIPT).read_bytes()==wanted and
        c.sha(flow/'scripts_3D'/SCRIPT)==record['diagnosis_sha256'],'Installed diagnosis differs')
    c.require((flow/'scripts_3D'/HELPER).read_bytes()==helper.encode() and
        c.sha(flow/'scripts_3D'/HELPER)==record['helper_sha256'],'Installed DEF helper differs')
    return record


def load(path,name):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module;spec.loader.exec_module(module);return module


def group(folder,name):
    saved=sys.modules.get('mol_hbt_common');sys.path.insert(0,str(folder))
    try:
        helper=load(folder/HELPER,name+'_helper');sys.modules['mol_hbt_common']=helper
        module=load(folder/SCRIPT,name+'_diagnosis')
    finally:
        sys.path.pop(0)
        if saved is None:sys.modules.pop('mol_hbt_common',None)
        else:sys.modules['mol_hbt_common']=saved
    return helper,module


def full_audit(root,output):
    root=Path(root);paths=c.read(root/'submission_output/paths.json');results=Path(paths['RESULTS_DIR'])
    # No timing instrumentation or writes into previously collected live evidence.
    os.environ.pop('ENGINE_V27_PROFILE_PATH',None)
    os.environ['WORK_HOME']=str(root/'work')
    ha,a=group(c.HERE/'reference_checks','oracle27')
    hb,b=group(root/'work/flow/scripts_3D','actual27')
    defs=results/'4_1_cts.def';all_records=ha.parse_nets(defs)
    selected=[dataclasses.asdict(x) for x in all_records if a.is_hbt_split_net(x.name)]
    actual=hb.parse_nets(defs,keep_net=a.is_hbt_split_net) if os.environ['ENGINE_V27_CHECK_MODE']=='selected' else [x for x in hb.parse_nets(defs) if a.is_hbt_split_net(x.name)]
    c.require(selected==[dataclasses.asdict(x) for x in actual],'All selected DEF records differ')
    expected_pins={k:v for k,v in a.build_net_pins(defs).items() if a.is_hbt_split_net(k)}
    actual_pins=b.build_net_pins(defs,split_only=True) if os.environ['ENGINE_V27_CHECK_MODE']=='selected' else {k:v for k,v in b.build_net_pins(defs).items() if a.is_hbt_split_net(k)}
    c.require(expected_pins==actual_pins,'Complete selected net pins differ')
    aa=a.run_diagnosis(results,5000,1000000,split_only=True);bb=b.run_diagnosis(results,5000,1000000,split_only=True)
    c.require([dataclasses.asdict(x) for x in aa]==[dataclasses.asdict(x) for x in bb],'Full ranked diagnosis differs')
    c.require([dataclasses.asdict(x) for x in aa if a.strict_failure(x)]==[dataclasses.asdict(x) for x in bb if b.strict_failure(x)],'Strict failure set differs')
    r=dict(status='success',all_selected_DEF_records_equal=True,all_selected_pins_equal=True,all_ranked_records_equal=True,
        all_strict_failures_equal=True,total_DEF_nets=len(all_records),selected_DEF_nets=len(selected),selected_pin_nets=len(expected_pins),
        ranked_records=len(aa),strict_failures=sum(a.strict_failure(x) for x in aa),included_in_entry_timing=False)
    c.dump(output,r);return r


def audit(root):
    root=Path(root);diag=root/'diagnostics';mode=c.read(diag/'defcheck27_patch.json')['mode']
    env=dict(os.environ,ENGINE_V27_CHECK_MODE=mode,PYTHONDONTWRITEBYTECODE='1')
    env.pop('ENGINE_V27_PROFILE_PATH',None)
    execution=c.run([sys.executable,'-B',str(c.HERE/'check27.py'),'audit',str(root),str(root/'defcheck27_audit.json')],root/'defcheck27_audit.log',180,env)
    result=c.read(root/'defcheck27_audit.json');result['execution']=execution
    rows=[json.loads(s) for s in (diag/'defcheck27_profile.jsonl').read_text().splitlines()]
    expected={'parse_guides':2,'parse_components_multiline':1,'parse_nets':1,'build_net_pins':1,'parse_grt_missing':1,'run_diagnosis':1}
    c.require({k:sum(x['label']==k for x in rows) for k in expected}==expected and len(rows)==7,'Diagnostic profile operation set differs')
    c.require(all(x['return_code']==0 for x in rows),'Diagnostic stage failed')
    result['live_profile']=rows;return result


def timings(rounds):
    good=[rd for rd in rounds if all(rd['arms'].get(k,{}).get('status')=='success' and
        rd['arms'][k].get('equivalence',{}).get('equivalent') for k in ROLES) and rd.get('pair_checks',{}).get('selected',{}).get('equal')]
    value=finalize_results.timings(good,'selected')
    for p in value['pairs']:p['saved_seconds']=p['control_entry']-p['trial_entry']
    if good:
        value['median_paired_saved_seconds']=statistics.median(x['saved_seconds'] for x in value['pairs'])
        value['diagnostic_stage_medians']={role:{label:statistics.median(sum(x['seconds'] for x in rd['arms'][role]['defcheck_audit']['live_profile'] if x['label']==label) for rd in good)
            for label in ('parse_guides','parse_components_multiline','parse_nets','build_net_pins','parse_grt_missing','run_diagnosis')} for role in ROLES}
    return {'DEF_object_selection':value}


if __name__=='__main__':
    c.require(len(sys.argv)==4 and sys.argv[1]=='audit','Use check27.py audit ROOT OUTPUT')
    print(json.dumps(full_audit(*sys.argv[2:])))
