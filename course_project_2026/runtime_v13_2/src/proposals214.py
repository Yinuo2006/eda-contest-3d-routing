"""Atomic estimated-path attribution and exact complete-cohort pair geometry."""
import collections,math,os,time
from pathlib import Path
import common as c
import closed_score214,numeric226,spatial91,structural_score268
COHORTS={};DIAGNOSTICS={};WORK=[];GEOMETRY_WORK=[];WEIGHTS={};COUNTS={};TNS=0.;CENSORED=False;_FUNCTION=None
def configure(root,inventory):
    global COHORTS,DIAGNOSTICS,WEIGHTS,COUNTS,TNS,CENSORED
    COHORTS,DIAGNOSTICS=closed_score214.read(Path(root)/'closure214.tsv',inventory)
    WEIGHTS={n:{tuple(g['loads']):float(g['multiplicity']) for g in gs} for n,gs in COHORTS.items()};COUNTS={n:{tuple(g['loads']):g['multiplicity'] for g in gs} for n,gs in COHORTS.items()};TNS=0.;CENSORED=False;meta=dict(structural_only=True,STA_queries=0,actual_route_gain_prediction=False)
    c.dump(Path(root)/'atomic226_proof.json',dict(**meta,planning_minimum_covered_structural_endpoints=128,geometry_reference_work_cap_per_net=100000000,one_pair_per_original_net=True))
def proposals(net,rows,units,die,pitch,origin,size,occupied,pitches=8):
    global _FUNCTION
    c.require(net in COHORTS and pitches==8 and units>=1 and pitch==round(6.4*units),'Joint226 input contract')
    if CENSORED or not any(WEIGHTS[net].values()):
        WORK.append(dict(net=net,admitted=False,reason='censored_timing' if CENSORED else 'no_complete_structural_endpoint'));return []
    began=time.monotonic();potential=collections.defaultdict(float);positive=[]
    for cohort in COHORTS[net]:
        key=tuple(cohort['loads']);weight=WEIGHTS[net][key]
        if weight<=0:continue
        positive.append((key,weight))
        for name in key:potential[name]+=weight/len(key)
    drivers=[r for r in rows if r['kind']=='D'];all_loads=[r for r in rows if r['kind']=='L'];loads=[r for r in all_loads if potential[r['pin']]>0]
    c.require(len(drivers)==1 and loads,'Missing original driver/active root');driver=drivers[0];dc=driver['center'];dist=lambda a,b:sum(abs(a[i]-b[i]) for i in (0,1))
    sources=[(*xy,*center) for _,xy,center in spatial91.sites(dc,units,die,pitch,origin,size,occupied,2)]
    anchors=sorted(loads,key=lambda r:(-dist(dc,r['center'])*math.sqrt(potential[r['pin']]),r['pin']))[:16]
    returns={}
    for row in anchors:
        for _,xy,center in spatial91.sites(row['center'],units,die,pitch,origin,size,occupied,8):returns[xy]=center
    dense=len(returns);xs=set();ys=set()
    for point in [dc]+[r['center'] for r in anchors]:
        snap=[round((point[i]-size[i]/2-origin[i])/pitch) for i in (0,1)]
        xs.update(origin[0]+pitch*(snap[0]+k) for k in (-1,0,1));ys.update(origin[1]+pitch*(snap[1]+k) for k in (-1,0,1))
    for x in sorted(xs):
        for y in sorted(ys):
            xy=(x,y)
            if xy not in occupied and all(die[i]<=xy[i] and xy[i]+size[i]<=die[i+2] for i in (0,1)):returns[xy]=tuple(xy[i]+size[i]/2 for i in (0,1))
    c.require(len(returns)<=dense+102*102,'Joint226 unbounded return pool')
    sites=[(*xy,*center) for xy,center in sorted(returns.items())];index={r['pin']:i for i,r in enumerate(loads)}
    groups=[([index[name] for name in key],weight) for key,weight in positive]
    if _FUNCTION is None:_FUNCTION=numeric226.load(Path(os.environ['ENGINE_V203_LIBRARY']))
    numeric_loads=[(*r['center'],dist(dc,r['center']),0.) for r in loads]
    result=numeric226.native(_FUNCTION,sources,sites,numeric_loads,groups,dc,units,32*pitch,2*pitch,cap=100000000)
    radius338=32
    extended419=numeric226.native(_FUNCTION,sources,sites,numeric_loads,groups,dc,units,64*pitch,2*pitch,cap=100000000)
    choose419=extended419['status']=='selected' and (result['status']!='selected' or extended419['score']>result['score'])
    if choose419 and result['status']=='selected':
        import expand274
        def peak419(value):
            moved419=sorted(loads[i]['pin'] for i,v in enumerate(value['mask']) if v)
            stub419=dict(moved_loads=moved419,source_site_dbu=list(sources[value['source']][:2]),return_site_dbu=list(sites[value['ret']][:2]),added_HBTs=2)
            final419=expand274.expand(stub419,rows,units,size,pitch,8)
            count419=len(final419['moved_loads'])
            return max(len(all_loads)-count419+1,count419)
        # The source component has the retained loads plus one outward HBT;
        # the return component drives the moved loads. The upper link has fanout1.
        choose419=peak419(extended419)<=peak419(result)
    if choose419:
        result=extended419;radius338=64

    GEOMETRY_WORK.append(dict(net=net,status=result['status'],sources=len(sources),return_sites=len(sites),all_loads=len(all_loads),active_loads=len(loads),positive_cohorts=len(groups),cohort_references=sum(len(g[0]) for g in groups),work_cap=100000000,wall_seconds=time.monotonic()-began))
    if result['status']!='selected':WORK.append(dict(net=net,admitted=False,reason=result['status']));return []
    moved=sorted(loads[i]['pin'] for i,v in enumerate(result['mask']) if v)
    candidate=dict(original_net=net,driver=driver['pin'],original_fanout=len(all_loads),source_site_dbu=list(sources[result['source']][:2]),return_site_dbu=list(sites[result['ret']][:2]),moved_loads=moved,added_HBTs=2,maximum_extra_proxy_um=result['extra'],RC_or_slack_prediction=False,resource_capacity_checked=False)
    credit=structural_score268.score(candidate,rows,COHORTS[net],WEIGHTS[net],COUNTS[net],units,size)
    c.require(math.isfinite(result['score']) and math.isclose(result['score'],credit['credit'],rel_tol=1e-12,abs_tol=1e-8) and moved==credit['moved_loads'],'Joint native/Python complete-cohort credit differs')
    passed=credit['credit']>0 and credit['covered_structural_endpoints']>=128;WORK.append(dict(net=net,geometry='local32_then_return64',admitted=passed,**credit))
    if not passed:return []
    return [dict(candidate,geometry_mode214='local32_then_return64',return_radius_pitches214=radius338,independent_geometry_score203=result['score'],structural_weighted_length_score=credit['normalized_credit'],closure214_credit=credit,score_units=credit['score_units'],actual_timing_prediction=False)]

_core_proposals282=proposals
def proposals(*args,**kwargs):
    pool=_core_proposals282(*args,**kwargs)
    if not pool:return pool
    import expand274
    net,rows,units,die,pitch,origin,size=args[:7]
    return [expand274.expand(a,rows,units,size,pitch,8) for a in pool]
