"""Evaluate the same fresh Make config with a literal current FLOW_HOME override."""
import hashlib
import os
from pathlib import Path
import re
import sys
import common as c
import direct_grt

MODES = ('control', 'fixed_root')
ROOT_DEFINITION = 'export FLOW_HOME ?= $(shell pwd)'
PRELUDE = 'flow_home.mk'


def prelude_content(flow):
    return 'FLOW_HOME := '+str(flow)+'\n'


def command(env, args):
    mode = env.get('ENGINE_V16_MAKEHOME_MODE')
    c.require(mode in MODES, 'Unknown V16 Make root mode')
    c.require(args and args[-1] == 'vars' and all('=' in x and not x.startswith('-') for x in args[:-1]),
              'V16 supports only the fresh vars target with explicit assignments')
    c.require(not any(x.startswith('FLOW_HOME=') for x in args), 'FLOW_HOME already overridden')
    flow = Path(env['CAL_FLOW_ROOT']).resolve(strict=True)
    c.require(str(flow) == env['CAL_FLOW_ROOT'], 'FLOW_HOME must be the physical fresh flow path')
    c.require(re.fullmatch(r'/[A-Za-z0-9_./-]+', str(flow)), 'Unsupported Make evaluation path characters')
    c.require(flow == Path(env['CAL_RUN_WORK']).resolve(strict=True)/'flow', 'Unexpected fresh flow root')
    c.require('FLOW_HOME' not in env, 'Inherited FLOW_HOME unsupported; retain original evidence')
    direct_grt.validate(flow)
    text = (flow/'Makefile').read_text('utf-8')
    c.require(text.splitlines().count(ROOT_DEFINITION) == 1, 'Frozen recursive FLOW_HOME definition changed')
    values = {}
    for item in args[:-1]:
        key, value = item.split('=', 1)
        c.require(key not in values, 'Duplicate Make assignment: '+key)
        values[key] = value
    c.require(values.get('DESIGN_CONFIG') == env['CAL_DESIGN_CONFIG'] and
              values.get('WORK_HOME') == env['CAL_RUN_WORK'] and
              values.get('FLOW_VARIANT') == env['CAL_VARIANT'], 'Fresh Make scope differs')
    result = ['make'] + list(args[:-1])
    if mode == 'fixed_root':
        # Avoid --eval: its bookkeeping leaked into vars.sh on the server.
        # An ordinary private first makefile retains origin=file and keeps
        # the pinned original Makefile untouched.
        result += ['-f', str(Path(env['CAL_DIAG'])/PRELUDE), '-f', 'Makefile']
    return result + ['vars']


def run(env, args):
    cmd = command(env, args)
    diag = Path(env['CAL_DIAG'])
    if env['ENGINE_V16_MAKEHOME_MODE']=='fixed_root':
        c.write(diag/PRELUDE,prelude_content(env['CAL_FLOW_ROOT']))
    c.dump(diag/'makehome_plan.json', dict(mode=env['ENGINE_V16_MAKEHOME_MODE'], command=cmd,
        original_command=['make']+args, fresh_flow_home=env['CAL_FLOW_ROOT'],
        definition=ROOT_DEFINITION, makefile_sha256=c.sha(Path(env['CAL_FLOW_ROOT'])/'Makefile'),
        historical_configuration_used=False))
    c.run(cmd, diag/'makehome_make.log', int(env['ENGINE_ROUTE_TIMEOUT']),
          env=dict(env), cwd=env['CAL_FLOW_ROOT'])
    print('ENGINE_V16_MAKEHOME: fresh vars completed; mode='+env['ENGINE_V16_MAKEHOME_MODE'], flush=True)


def proof(folder, mode):
    root = Path(folder);diag = root/'diagnostics'
    r = c.read(diag/'makehome_plan.json')
    c.require(mode in MODES and r['mode'] == mode, 'Actual Make root mode differs')
    c.require(r['definition'] == ROOT_DEFINITION and not r['historical_configuration_used'],
              'Unexpected Make expansion plan')
    cmd = r['command'];original = r['original_command']
    expected = original[:-1]+(['-f',str(diag/PRELUDE),'-f','Makefile'] if mode=='fixed_root' else [])+['vars']
    c.require(cmd == expected, 'Actual Make command differs')
    if mode=='fixed_root':
        c.require((diag/PRELUDE).read_text('utf-8')==prelude_content(r['fresh_flow_home']),
                  'Fresh Make prelude differs')
    execution = c.read(diag/'makehome_make.log.execution.json')
    c.require(execution['returncode'] == 0 and execution['command'] == cmd, 'Make did not complete as planned')
    c.require(r['makefile_sha256'] == c.read(c.HERE/'reference_direct_v9.json')['makefile_sha256'],
              'Makefile SHA changed')
    c.require(c.sha(root/'work/flow/Makefile') == r['makefile_sha256'], 'Makefile changed after vars')
    capture = (diag/'generator_input.bin').read_bytes().split(b'\0')
    c.require(len(capture) == 4 and capture[0].decode() == r['fresh_flow_home'], 'Actual generator root differs')
    return dict(mode=mode, actual_command_verified=True, fresh_generator_input=True,
                makefile_unchanged=True, make_execution_seconds=execution['wall_seconds'])


def config_view(folder):
    root = Path(folder).resolve(strict=True)
    # Only the concrete arm directory is replaced. No sorting, whitespace
    # stripping, line exclusion, value filtering, or shell evaluation occurs.
    needle = root.as_posix().encode('utf-8')
    return {ext:(root/'diagnostics'/('vars.recorded'+ext)).read_bytes().replace(needle, b'<ARM>')
            for ext in ('.sh', '.tcl', '.gdb')}


def config_compare(left, right, output):
    a, b = config_view(left), config_view(right)
    delta = [ext for ext in a if a[ext] != b[ext]]
    record = dict(equal=not delta, different_files=delta,
        normalization='only literal absolute fresh arm directory to <ARM>; all remaining bytes retained',
        control_sha256={k:hashlib.sha256(v).hexdigest() for k,v in a.items()},
        trial_sha256={k:hashlib.sha256(v).hexdigest() for k,v in b.items()})
    if delta:
        # Persist exact differing normalized bytes for diagnosis before rejection.
        for ext in delta:
            Path(str(output)+'.control'+ext).write_bytes(a[ext])
            Path(str(output)+'.trial'+ext).write_bytes(b[ext])
    c.dump(output, record)
    return record


if __name__ == '__main__':
    c.require(len(sys.argv)>2 and sys.argv[1]=='run', 'Use makehome16.py run <Make assignments> vars')
    run(os.environ, sys.argv[2:])
