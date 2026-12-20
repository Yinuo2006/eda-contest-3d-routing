"""Fresh optional RAM-backed workspace; publication and cleanup precede return.

Selection uses filesystem identity and free space only. Routing policy is unchanged.
No output or analysis from earlier calls is reused. Unavailable scratch falls back
before the routing call; a routing failure is never retried with another policy.
"""
import copy
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
import traceback

import common as c
import run_general


def validate_requested(o):
    inp=o.input_dir.resolve(strict=True);pdk=o.platform_dir.resolve(strict=True)
    binary=o.binary.resolve(strict=True);out=o.output_dir.resolve()
    for p in (inp.parent,pdk,c.HERE,binary.parent):
        c.require(out!=p and out not in p.parents and p not in out.parents,
                  'Output overlaps input/program')
    c.require(not out.exists() or not any(out.iterdir()),'Output must be new or empty')
    out.mkdir(parents=True,exist_ok=True)
    return inp,out


def choose_root(inp,out):
    root=Path('/dev/shm')
    need=max(1024**3,24*sum((inp/n).stat().st_size for n in ('4_1_cts.def','4_cts.sdc')))
    try:
        if not root.is_dir() or not os.access(str(root),os.W_OK|os.X_OK):
            return None,'unavailable',need
        if root.stat().st_dev==out.stat().st_dev:return None,'same_device',need
        if shutil.disk_usage(str(root)).free<need:return None,'insufficient_space',need
    except OSError:return None,'unavailable',need
    return root,'separate_device_with_space',need


def publish(live,out):
    names=['5_1_grt.odb','route.guide','submission.env']
    names+=['diagnostics/async272.tsv']
    # Small reproducibility metadata; no discarded-workspace paths are published.
    names+=['diagnostics/grt_make.log.execution.json','diagnostics/partition220.tsv']
    if (live/'capacity/adaptive180.tsv').is_file():names+=['capacity/adaptive180.tsv']
    names+=['diagnostics/strict_mls270.json']
    for extra in ('port269.tsv','closure214.tsv.stats.tsv','classifier361.tsv','clock371.tsv','nativeguide383.jsonl','pipeline386.json'):
        if (live/'diagnostics'/extra).is_file():names+=['diagnostics/'+extra]
    names += [str(p.relative_to(live)) for p in sorted((live/'diagnostics').glob('native_cone261_*.tsv'))]
    for name in names:
        src=live/name;dst=out/name;dst.parent.mkdir(parents=True,exist_ok=True)
        with src.open('rb') as a,dst.open('xb') as b:shutil.copyfileobj(a,b,8*1024*1024)
    expected={n:c.sha(live/n) for n in ('5_1_grt.odb','route.guide')}
    c.require(expected=={n:c.sha(out/n) for n in expected},'Published final files differ')
    return expected


def run(o):
    began=time.monotonic();inp,out=validate_requested(o)
    root,reason,need=choose_root(inp,out)
    evidence=dict(version=185,mode='direct' if root is None else 'fresh_separate_device',
        reason=reason,space_threshold_bytes=need,history_used=False,
        policy_unchanged=True,cleanup_in_entry_timer=True,publication_in_entry_timer=True)
    if root is None:
        code=run_general.run(o)
        evidence.update(status='success' if code==0 else 'failed',cleanup_seconds=0.0,
                        wrapper_seconds=time.monotonic()-began)
        c.dump(out/'workspace185.json',evidence)
        return code
    owned=None;row=None;code=1
    try:
        owned=Path(tempfile.mkdtemp(prefix='open3d_entry_',dir=str(root)))
        # Resolve and check ownership before any recursive removal.
        c.require(owned.parent.resolve()==root.resolve() and owned.name.startswith('open3d_entry_'),
                  'Unexpected private workspace')
        live=owned/'output';inner=copy.copy(o);inner.output_dir=live
        code=run_general.run(inner)
        row=c.read(live/'entry_record74.json')
        if code==0:
            pub=time.monotonic();evidence['final_hashes']=publish(live,out)
            evidence['publication_seconds']=time.monotonic()-pub
        else:
            c.dump(out/'failure_diagnostics.json',c.tail_diagnostics(live))
            for name in ('entry_traceback.txt','route_entry.log'):
                if (live/name).is_file():shutil.copyfile(live/name,out/name)
    except Exception as exc:
        code=1
        row=row or dict(status='failed',history_used=False,case_specific_policy=False,
                        actual_CPU_budget=8,case=inp.parent.name)
        row.update(status='failed',error=type(exc).__name__+': '+str(exc))
        c.write(out/'workspace185_traceback.txt',traceback.format_exc())
    finally:
        clean=time.monotonic()
        if owned is not None:
            try:
                c.require(owned.parent.resolve()==root.resolve() and owned.name.startswith('open3d_entry_'),
                          'Unexpected cleanup target')
                shutil.rmtree(str(owned));evidence['private_directory_removed']=not owned.exists()
            except Exception as exc:
                code=1;evidence['cleanup_error']=str(exc)
        evidence.update(cleanup_seconds=time.monotonic()-clean,
                        status='success' if code==0 else 'failed',
                        wrapper_seconds=time.monotonic()-began)
        row=row or dict(status='failed',history_used=False,case_specific_policy=False,actual_CPU_budget=8)
        if code:row['status']='failed'
        row['workspace185']=evidence
        c.dump(out/'entry_record74.json',row)
        c.dump(out/'workspace185.json',evidence)
    return code
