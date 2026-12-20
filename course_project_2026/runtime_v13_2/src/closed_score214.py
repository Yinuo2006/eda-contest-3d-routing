"""Structural complementary-endpoint credit. Units are um*endpoints, not ns."""
import collections
import csv
from pathlib import Path


def require(value,message):
    if not value:raise ValueError(message)


def read(path,inventory):
    expected={(net,r['pin']) for net,rows in inventory.items() for r in rows if r['kind']=='L'}
    roots={};endpoints=collections.defaultdict(set)
    with Path(path).open(encoding='utf8',newline='') as f:
        reader=csv.DictReader(f,delimiter='\t')
        require(reader.fieldnames==['kind','net','load','complete','visited','instances','endpoint','reason'],'Closure table schema differs')
        for row in reader:
            key=(row['net'],row['load']);require(key in expected,'Unknown original closure root')
            if row['kind']=='root':
                require(key not in roots and row['complete'] in ('0','1'),'Repeated or invalid original closure root')
                complete=row['complete']=='1';visits=int(row['visited']);require(0<=visits<=65537,'Per-root closure budget exceeded')
                require((row['reason']=='complete')==complete,'Closure completion reason differs')
                roots[key]=dict(complete=complete,visited=visits,reason=row['reason'])
            else:
                require(row['kind']=='endpoint' and key in roots and roots[key]['complete'],'Unknown/incomplete root credited')
                ep=row['endpoint'];require(ep.startswith(('pin:','port:')) and ep not in endpoints[key],'Duplicate/invalid structural endpoint')
                endpoints[key].add(ep)
    require(set(roots)==expected,'Original data-root census differs')
    visited=sum(r['visited'] for r in roots.values());require(visited<=4000001,'Global closure work budget exceeded')
    result={};diagnostics={}
    for net,rows in inventory.items():
        names=[r['pin'] for r in rows if r['kind']=='L'];unknown=[p for p in names if not roots[(net,p)]['complete']]
        diagnostics[net]=dict(roots=len(names),unknown_roots=len(unknown),visited=sum(roots[(net,p)]['visited'] for p in names))
        if unknown:result[net]=[];continue
        incidence=collections.defaultdict(list)
        for pin in names:
            for ep in endpoints[(net,pin)]:incidence[ep].append(pin)
        counter=collections.Counter(tuple(sorted(v)) for v in incidence.values())
        result[net]=[dict(loads=list(pins),multiplicity=n) for pins,n in sorted(counter.items())]
        diagnostics[net].update(unique_structural_endpoints=len(incidence),cohorts=len(counter))
    return result,dict(roots=len(roots),complete_roots=sum(r['complete'] for r in roots.values()),visited=visited,nets=diagnostics,
                       primary_is_structural_credit_not_timing_forecast=True)


def score(candidate,rows,cohorts,units,size):
    moved=set(candidate['moved_loads']);dc=next(r['center'] for r in rows if r['kind']=='D')
    sc=[candidate['source_site_dbu'][i]+size[i]/2 for i in (0,1)];rc=[candidate['return_site_dbu'][i]+size[i]/2 for i in (0,1)]
    distance=lambda a,b:sum(abs(a[i]-b[i]) for i in (0,1));source_offset=distance(dc,sc)
    saved={r['pin']:(distance(dc,r['center'])-source_offset-distance(rc,r['center']))/units for r in rows if r['kind']=='L'}
    credit=0.;covered=joint=0
    for cohort in cohorts:
        if all(pin in moved for pin in cohort['loads']):
            gain=max(0.,min(saved[pin] for pin in cohort['loads']))
            if gain>0:
                n=cohort['multiplicity'];credit+=n*gain;covered+=n
                if len(cohort['loads'])>1:joint+=n
    return dict(credit=credit,covered_structural_endpoints=covered,complementary_structural_endpoints=joint)
