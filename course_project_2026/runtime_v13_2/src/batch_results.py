"""Strict evidence for a new route policy and thread-count determinism."""
import csv
import math
import common as c

FIELDS=('iteration','workers','active_workers','batch_nets','batches','selected','routed','restored',
        'expanded','pushes','peak_queue','retained_bytes','path_hash','search_seconds','total_seconds')
WORK=('iteration','batch_nets','batches','selected','routed','restored','expanded','pushes','peak_queue','path_hash')


def proof(directory,stage_proof,workers,batch_nets=32):
    policy=workers if isinstance(workers,dict) else {10:workers,20:workers}
    expected={name.replace('stages_','batch_')+'.tsv':p['stages'].get('maze_2d',{}).get('calls',0)
              for name,p in stage_proof.items()}
    expected={k:v for k,v in expected.items() if v and policy[int(k[6:-4])]}
    c.require({p.name for p in directory.iterdir()}==set(expected)|{n.replace('batch_','policy_') for n in expected}|{n.replace('batch_','select36_') for n in expected}|{n.replace('batch_','feedback37_') for n in expected},'Batch/policy evidence file set differs')
    result={}
    for name,calls in expected.items():
        actual_workers=policy[int(name[6:-4])]
        with (directory/name).open(newline='') as f:
            reader=csv.DictReader(f,delimiter='\t')
            c.require(tuple(reader.fieldnames or ())==FIELDS,'Batch columns differ')
            rows=[{k:float(v) if k.endswith('_seconds') else int(v) for k,v in r.items()} for r in reader]
        c.require(len(rows)==calls,'Batch call count differs')
        for r in rows:
            c.require(all(math.isfinite(v) and v>=0 for v in r.values()),'Invalid batch evidence value')
            c.require(r['workers']==actual_workers and r['batch_nets']==batch_nets and r['active_workers']<=actual_workers,
                      'Batch worker/configuration evidence differs')
            c.require(r['routed']+r['restored']==r['selected'] and
                      (r['active_workers']>0 if r['selected'] else r['active_workers']==0),
                      'Batch route accounting differs')
            c.require(r['search_seconds']<=r['total_seconds']+0.001,'Batch search time exceeds total')
        result[name]=rows
    return result


def capacity_equal(case,row):
    ref=c.read(c.HERE/'reference_v3.json')['cases'][case]['baseline']['capacity']
    actual=dict(rows=row['capacity']['rows'],markers=[list(m[:10]) for m in row['capacity']['markers']])
    c.require(actual==ref,'Baseline capacities differ from v3')
    return True


def matched(a,b):
    c.require(a['guide_sha256']==b['guide_sha256'],'Batch guides depend on thread count/round')
    c.require(a['audit']==b['audit'],'Batch physical/net/guide audit differs')
    select=lambda r:{name:[{key:line[key] for key in WORK} for line in rows]
                     for name,rows in r['batch_proof'].items()}
    c.require(select(a)==select(b),'Batch search/commit work depends on thread count/round')
    return dict(guide_byte_equal=True,physical_and_net_audit_equal=True,search_work_and_path_hashes_equal=True)
