"""Fresh-input one-pair structural selection; no timing or historical quality lookup."""
import math
import os
import sys
from collections import defaultdict
from pathlib import Path
import common as c
import mls87
import spatial91
import graph90

MODES={'off':0,'pair1':1,'pair4':4,'wide4':4,'return8':4}
ACCESS_PITCHES={'off':2,'pair1':2,'pair4':2,'wide4':4,'return8':8}


def select(root,mode):
    root=Path(root);c.require(mode in MODES,'Unknown strict MLS mode')
    ds=mls87.table(root/'hbt82_design.tsv');hb=mls87.table(root/'hbt82_instances.tsv')
    c.require(len(ds)==1 and hb,'Missing original grid metadata')
    units=int(ds[0][1]);die=tuple(map(int,ds[0][2:]));pitch=round(6.4*units)
    sizes={(int(r[4])-int(r[2]),int(r[5])-int(r[3])) for r in hb}
    origins={(int(r[2])%pitch,int(r[3])%pitch) for r in hb}
    c.require(len(sizes)==len(origins)==1,'Inconsistent original HBT geometry')
    size=next(iter(sizes));origin=next(iter(origins))
    c.require(min(size)>0 and max(size)<=pitch,'Invalid HBT dimensions')
    occupied={(int(r[2]),int(r[3])) for r in hb}
    c.require(len(occupied)==len(hb),'Duplicate original HBT site')
    counts=[max(0,math.floor((die[d+2]-origin[d])/pitch)-math.ceil((die[d]-origin[d])/pitch)+1) for d in (0,1)]
    capacity=counts[0]*counts[1];free_limit=3*capacity//10
    limit196=int(os.environ.get('ENGINE_V196_BUDGET','4'))
    c.require(limit196 in (0,1),'Invalid strict family budget196')
    budget=min(2*min(MODES[mode],limit196),max(0,free_limit-len(hb)));budget-=budget%2
    meta=dict(mls87.table(root/'mls87_meta.tsv'))
    c.require(meta['design_writes']=='0' and meta['net_limit']==os.environ['ENGINE_V172_TOP'] and os.environ['ENGINE_V172_TOP'] in ('64','16','8'),'Unexpected input inventory contract')
    nets=defaultdict(list)
    for r in mls87.table(root/'mls87_pins.tsv'):
        c.require(len(r)==8 and r[1] in ('D','L'),'Invalid structural terminal')
        nets[r[0]].append(dict(kind=r[1],pin=r[2],center=tuple(map(float,r[3:5])),
                              actual_pin_center=tuple(map(float,r[5:7])),downstream=int(r[7])))
    c.require(len(nets)==int(meta['accepted_nets']),'Input inventory census differs')
    import memo105
    memo_mode=os.environ.get('ENGINE_V105_MEMO','off')
    c.require(memo_mode in ('off','on'),'Unknown memo mode')
    import proposals214
    proposals214.configure(root,nets)
    memo=memo105.BestMemo(proposals214.proposals) if memo_mode=='on' else None
    propose=memo or proposals214.proposals
    remaining=set(nets);groups=[];actions=[]
    while len(groups)*2<budget:
        candidates=[]
        for n in sorted(remaining):
            c.require('__MLS__' not in n,'Only original nets eligible')
            pool=propose(n,nets[n],units,die,pitch,origin,size,occupied,ACCESS_PITCHES[mode])
            if pool:candidates.append(pool[0])
        if not candidates:break
        candidate=min(candidates,key=lambda r:(-r['structural_weighted_length_score'],r['original_net'],r['moved_loads'],r['source_site_dbu'],r['return_site_dbu']))
        net=candidate['original_net'];rows=nets[net];driver=next(r for r in rows if r['kind']=='D')
        loads={r['pin']:list(r['center']) for r in rows if r['kind']=='L'}
        branches={p:dict(source_site_dbu=candidate['source_site_dbu'],return_site_dbu=candidate['return_site_dbu']) for p in candidate['moved_loads']}
        graph=graph90.pair_graph(net,driver['pin'],loads,branches,len(groups))
        groups.append(dict(net=net,driver=driver['pin'],fanout=len(loads),driver_center_dbu=list(driver['center']),load_centers_dbu=loads,graph=graph))
        actions.append(candidate);remaining.remove(net)
        for key in ('source_site_dbu','return_site_dbu'):
            site=tuple(candidate[key]);c.require(site not in occupied,'Shared HBT site across original nets');occupied.add(site)
    radius203=actions[0]['return_radius_pitches214'] if actions else 32
    original=[dict(name=r[0],master=r[1],**{k:int(v) for k,v in zip(('x0','y0','x1','y1'),r[2:6])}) for r in hb]
    plan=dict(schema_version=2,batch_schema_version=1,role=mode,apply=int(bool(groups)),net='@batch',driver='@batch',
        metadata=dict(units=units,pitch_dbu=pitch,diearea_dbu=list(die),hbt_wh_dbu=list(size),access_offset_pitches=radius203,source_access_offset_pitches=(2 if mode=='return8' else ACCESS_PITCHES[mode])),original_hbts=original,groups=groups,
        fanout=sum(g['fanout'] for g in groups),actual_added_hbts=2*len(groups),requested_added_hbt_budget=budget,hbt_capacity=capacity,
        graph=dict(nodes=[n for g in groups for n in g['graph']['nodes']],subnets=[s for g in groups for s in g['graph']['subnets']],
                   loads=[p for g in groups for p in g['graph']['loads']],added_hbts=2*len(groups)))
    proof=graph90.validate(plan)
    report=dict(status='success',mode=mode,inventory=meta,selected_nets=len(groups),actions=actions,strict_proof=proof,
        effective_added_HBT_budget=budget,hbt_capacity=capacity,hbt_free_limit=free_limit,clock_constraints_loaded_before_inventory=True,
        historical_results_used=False,RC_or_slack_prediction=False,official_quality_measured=False,access_offset_pitches=radius203,detour_offset_pitches=2,maximum_forced_length_ratio=1.05,
        policy='unit-count structural endpoint coverage and joint complete-cohort one-pair geometry; no STA queries or official gain prediction')
    c.dump(root/'mls90_plan.json',plan);c.dump(root/'mls90_selection.json',report)
    c.dump(root/'numeric203_work.json',dict(mode=os.environ['ENGINE_V203_GEOMETRY'],helper_sha256=c.sha(os.environ['ENGINE_V203_LIBRARY']),work=proposals214.GEOMETRY_WORK,geometry_only_not_RC_prediction=True))
    import hashlib,json
    canonical=json.dumps(proposals214.COHORTS,sort_keys=True,separators=(',',':')).encode()
    c.dump(root/'closure214_proof.json',dict(mode='unit_structural_complete_cohort_joint_geometry',helper_sha256=c.sha(os.environ['ENGINE_V203_LIBRARY']),graph=proposals214.DIAGNOSTICS,cohorts_sha256=hashlib.sha256(canonical).hexdigest(),candidate_credit=proposals214.WORK,selected_families=len(groups),strict_one_pair_per_original_net=True,old_results_used_for_selection=False,actual_timing_prediction=False))

    graph90.write_plan(root/'mls90_plan.tcl',plan)
    c.dump(root/'mls105_counters.json',dict(mode=memo_mode,calls=memo.calls if memo else 0,evaluations=memo.evaluations if memo else 0,hits=memo.hits if memo else 0,plan_sha256=c.sha(root/'mls90_plan.json'),selection_sha256=c.sha(root/'mls90_selection.json')))
    return plan,report


if __name__=='__main__':select(Path(sys.argv[1]),sys.argv[2])
