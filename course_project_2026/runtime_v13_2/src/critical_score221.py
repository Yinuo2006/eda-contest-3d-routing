"""Estimated negative-slack weighted *complete* branch coverage, not RC prediction."""
import collections,csv,math,re
from pathlib import Path

def require(value,message):
    if not value:raise ValueError(message)

def read(root,cohorts):
    root=Path(root);slacks={}
    with (root/'timing221.tsv').open() as f:
        reader=csv.DictReader(f,delimiter='\t');require(reader.fieldnames==['endpoint','status','slack_ui'],'Timing221 schema differs')
        for row in reader:
            ep=row['endpoint'];require(ep not in slacks and row['status'] in ('finite','unknown'),'Duplicate timing or unknown status')
            value=float(row['slack_ui']) if row['status']=='finite' else None
            require(value is None or math.isfinite(value),'Nonfinite timing advertised finite')
            slacks[ep]=value
    incidence=collections.defaultdict(lambda:collections.defaultdict(set))
    with (root/'closure214.tsv').open() as f:
        for row in csv.DictReader(f,delimiter='\t'):
            if row['kind']=='endpoint':incidence[row['net']][row['endpoint']].add(row['load'])
    require(set(slacks)=={ep for net in incidence.values() for ep in net},'Timing endpoint census incomplete')
    weights={};counts={}
    for net,rows in cohorts.items():
        grouped=collections.defaultdict(list)
        for ep,loads in incidence[net].items():grouped[tuple(sorted(loads))].append(ep)
        weights[net]={};counts[net]={}
        for cohort in rows:
            key=tuple(cohort['loads']);eps=grouped[key]
            require(len(eps)==cohort['multiplicity'],'Timing/structural cohort mismatch')
            weights[net][key]=sum(max(0.,-slacks[ep]) for ep in eps if slacks[ep] is not None)
            counts[net][key]=sum(slacks[ep] is not None and slacks[ep]<0 for ep in eps)
    text=(root/'timing221_tns.rpt').read_text();m=re.fullmatch(r'\s*tns max\s+([-+0-9.eE]+)\s*',text)
    require(m is not None,'Estimated global TNS report differs');tns=float(m.group(1));require(math.isfinite(tns) and tns<=0,'Invalid estimated global TNS')
    return weights,counts,tns,dict(endpoints=len(slacks),unknown=sum(v is None for v in slacks.values()),negative=sum(v is not None and v<0 for v in slacks.values()),estimated_global_TNS_ns=tns,unknown_gets_no_positive_credit=True,actual_route_gain_prediction=False)

def score(candidate,rows,cohorts,weights,counts,units,size):
    moved=set(candidate['moved_loads']);dc=next(r['center'] for r in rows if r['kind']=='D')
    source=[candidate['source_site_dbu'][i]+size[i]/2 for i in (0,1)];ret=[candidate['return_site_dbu'][i]+size[i]/2 for i in (0,1)]
    distance=lambda a,b:sum(abs(a[i]-b[i]) for i in (0,1));so=distance(dc,source)
    saved={r['pin']:(distance(dc,r['center'])-so-distance(ret,r['center']))/units for r in rows if r['kind']=='L'}
    span=sum(max(r['center'][i] for r in rows)-min(r['center'][i] for r in rows) for i in (0,1))/units
    require(span>0,'Zero input span');useful=set();credit=0.;negative=0
    for cohort in cohorts:
        key=tuple(cohort['loads']);weight=weights[key]
        if weight>0 and all(pin in moved for pin in key):
            gain=max(0.,min(saved[pin] for pin in key))
            if gain>0:credit+=weight*gain;negative+=counts[key];useful.update(key)
    return dict(credit=credit,normalized_credit=credit/span,covered_negative_estimated_endpoints=negative,
                moved_loads=sorted(useful),original_span_um=span,score_units='estimated_negative_ns_times_saved_um_divided_by_net_span_um',actual_timing_prediction=False)

def admitted(normalized_credit,global_tns):
    require(math.isfinite(normalized_credit) and math.isfinite(global_tns),'Nonfinite admission')
    return global_tns<0 and normalized_credit>=0.01*abs(global_tns)
