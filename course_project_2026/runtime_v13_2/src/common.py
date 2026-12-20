"""Standalone, Python 3.8-compatible helpers for the GRT engine experiment."""
import hashlib
import importlib.util
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
KEYS = ('drc', 'drt_wirelength_um', 'tns_ns', 'wns_ns', 'hbt_count', 'hbt_excess_count')



def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(8*1024*1024), b''):
            h.update(b)
    return h.hexdigest()


def read(p):
    return json.loads(Path(p).read_text('utf-8-sig'))


def dump(p, value):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write('\n')


def write(p, value):
    with Path(p).open('x', encoding='utf-8', newline='\n') as f:
        f.write(value)


def inventory(root):
    return {p.relative_to(root).as_posix(): sha(p) for p in sorted(Path(root).rglob('*'))
            if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}


def package_hashes():
    values = inventory(HERE)
    values.pop('manifest.json', None)
    require(values == read(HERE/'manifest.json'), 'Package files changed; extract a fresh verified ZIP')
    return dict(values, manifest_sha256=sha(HERE/'manifest.json'))


def run(args, log, timeout, env=None, cwd=None):
    """Stop the whole process group on timeout, including make/OpenROAD children."""
    began = time.monotonic()
    r = dict(command=[str(x) for x in args], returncode=None, timed_out=False)
    log = Path(log)
    with log.open('x', encoding='utf-8') as f:
        try:
            p = subprocess.Popen(r['command'], env=env, cwd=cwd, stdout=f,
                                 stderr=subprocess.STDOUT, start_new_session=True)
            try:
                r['returncode'] = p.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                r['timed_out'] = True
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
                r['returncode'] = p.returncode
        except OSError as exc:
            r['launch_error'] = str(exc)
    r['wall_seconds'] = time.monotonic()-began
    r['log'] = str(log)
    dump(log.with_name(log.name+'.execution.json'), r)
    require(r['returncode'] == 0 and not r['timed_out'],
            'Command failed: code=%s timeout=%s; %s' % (r['returncode'], r['timed_out'], log))
    return r


def tail_diagnostics(root):
    # Scan only this result subtree. Ancestors can legitimately be named
    # source/build/flow; testing absolute p.parts used to discard all logs.
    root=Path(root);result=[]
    forced={'route_entry.log','make_vars.log','makehome_make.log','config_preflight.log'}
    for p in sorted(root.rglob('*.log')):
        if any(x in p.relative_to(root).parts[:-1] for x in ('source','build','flow')):
            continue
        with p.open('rb') as f:
            f.seek(max(0,p.stat().st_size-12000));content=f.read().decode('utf-8',errors='replace')
        lines=content.splitlines()
        error_lines=[line for line in lines if re.search(
            r'error|segmentation|traceback|killed|unrecognized|unknown option|invalid option|'
            r'unsupported|not supported|not a valid identifier|usage:|not found|no such file|cannot|failed|appears in',
            line,re.IGNORECASE)]
        if error_lines or p.name in forced:
            result.append(dict(path=str(p),error_lines=error_lines[:30],tail=content[-6000:]))
    # The critical wrappers belong at the end so they survive the output cap.
    result.sort(key=lambda x:(Path(x['path']).name in forced,x['path']))
    return result[-20:]
