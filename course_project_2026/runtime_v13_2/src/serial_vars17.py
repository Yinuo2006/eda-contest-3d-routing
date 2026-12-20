"""Serialize this invocation's Make variables; keep the frozen Bash byte format.

Only conversion changes. Make still evaluates the full current design/PDK.
Unsupported locale/input features use the unchanged buffered Bash body.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

MODES = ('control', 'python_vars')
EXCLUDED = re.compile(r'^(?:MAKE|MAKEFLAGS|PERL5LIB|QT_QPA_PLATFORM|RESULTS_ODB|PUBLIC|ISSUE_SCRIPTS|'
    r'HOME|PWD|MAIL|SHELL|NPROC|NUM_CORES|FLOW_HOME|\\n|UNSET_VARIABLES_NAMES|PRESERVED_MAKE_ARGS|'
    r'do-step|get_variables|do-copy|CURDIR|OPEN_GUI|OPEN_GUI_SHORTCUT|COMMAND_LINE_ARGS)$')
PATTERNS = re.compile(r'_EXE$|PATH$|_CMD$|\.')


def wrapped(text):
    anchor = '# exclude system and CI variables\n'
    if text.count(anchor) != 1:
        raise ValueError('Unknown V17 generator anchor')
    branch = '''# V17: input capture and safe-root guard above still run for both arms.
if [[ "${ENGINE_V17_VARS_MODE:-control}" == python_vars ]]; then
  if ! shopt -q xpg_echo; then
    if python3 "${ENGINE_TOOL_ROOT}/serial_vars17.py" generate "$1" "$FLOW_ROOT" "$ORFS_ROOT"; then
      exit 0
    else
      v17_status=$?
      [[ "$v17_status" == 75 ]] || exit "$v17_status"
    fi
  fi
  echo 'ENGINE_V17_VARS: implementation=bash_fallback' >&2
fi
'''
    return text.replace(anchor, branch + anchor)


def render(issue, flow, parent):
    """No shell evaluation; preserve Bash read/parameter/echo output semantics."""
    # POSIX character classes and echo/read differ for non-ASCII locales and
    # carriage returns. Do not guess: use the frozen Bash implementation there.
    if not issue.isascii() or '\r' in issue or any(ord(x) < 32 and x not in '\n\t' for x in issue):
        return None
    if not all(re.fullmatch(r'/[A-Za-z0-9_/-]+', x) for x in (flow, parent)):
        return None
    sh = ['export FLOW_HOME=${FLOW_HOME:-$(pwd)}\n']
    tcl, gdb = [], []
    for line in issue.split('\n'):
        # Bash read -r with default IFS trims only leading/trailing space/tab.
        var = line.strip(' \t')
        if '=' not in var or var.startswith('PRESERVED_MAKE_ARGS='):
            continue
        # These deliberately differ for multiple '=' (the original generator
        # uses %=* and #*=). Do not silently repair unusual Make variable names.
        name, value = var.rsplit('=', 1)[0], var.split('=', 1)[1]
        if name[:1].isdigit() or 'MAKEFILE' in name or EXCLUDED.fullmatch(name) or PATTERNS.search(name):
            continue
        if value == "''":
            value = ''
        if name in ('GND_NETS_VOLTAGES', 'PWR_NETS_VOLTAGES'):
            sh.append("export %s='%s'\n" % (name, value))
            tcl.append('set env(%s) %s\n' % (name, value))
            gdb.append('set env %s %s\n' % (name, value))
            continue
        if value.startswith('/'):
            value = value.replace(flow, '${FLOW_HOME}').replace(parent, '${FLOW_HOME}/..')
        sh.append('export %s="%s"\n' % (name, value))
        if '$' in value:
            gdb.append('set env %s %s\n' % (name, value.replace('${FLOW_HOME}', 'getenv("FLOW_HOME")', 1)))
            tcl.append('set env(%s) "%s"\n' % (name, value.replace('${FLOW_HOME}', '$::env(FLOW_HOME)', 1)))
        else:
            tcl.append('set env(%s) "%s"\n' % (name, value))
            gdb.append('set env %s %s\n' % (name, value))
    # Original .tcl/.gdb do not exist if every line was excluded.
    return {'.sh': ''.join(sh).encode('ascii'),
            '.tcl': ''.join(tcl).encode('ascii') if tcl else None,
            '.gdb': ''.join(gdb).encode('ascii') if gdb else None}


def generate(stem, flow, parent):
    began = time.monotonic()
    if stem != 'vars':
        raise ValueError('Only fresh vars target supported')
    if any(Path(stem + ext).exists() or Path(stem + ext).is_symlink() for ext in ('.sh', '.tcl', '.gdb')):
        raise ValueError('V17 output already exists')
    issue = os.environ['ISSUE_VARIABLES']
    data = render(issue, flow, parent)
    if data is None:
        return 75  # No output written. Continue original buffered Bash body.
    for ext, value in data.items():
        if value is not None:
            with Path(stem + ext).open('xb') as stream:
                stream.write(value)
    print('ENGINE_V17_VARS: implementation=python', flush=True)
    if os.environ.get('ENGINE_V8_CAPTURE_VARS') == '1':
        record = dict(implementation='python', fresh_make_input=True,
            issue_sha256=hashlib.sha256(issue.encode('utf-8')).hexdigest(),
            output_sha256={ext:hashlib.sha256(value).hexdigest() if value is not None else None
                           for ext,value in data.items()},
            conversion_seconds=time.monotonic()-began)
        with (Path(os.environ['CAL_DIAG'])/'serial_vars_execution.json').open('x',encoding='utf-8') as stream:
            json.dump(record,stream,indent=2)
            stream.write('\n')
    return 0


def proof(folder, mode):
    import common as c
    root=Path(folder); diag=root/'diagnostics'
    c.require(mode in MODES, 'Unknown V17 mode')
    patch=c.read(diag/'vars_patch.json')
    c.require(patch.get('serialization_mode')==mode, 'Actual installed V17 mode differs')
    # Includes the wrapper plus conversion within the actual Make invocation.
    text=(diag/'makehome_make.log').read_text('utf-8',errors='replace')
    q=diag/'serial_vars_execution.json'
    if mode=='control':
        c.require(not q.exists() and 'ENGINE_V17_VARS: implementation=' not in text,
                  'Control unexpectedly used Python conversion')
        return dict(mode=mode, actual_implementation='bash', full_config_audit_required=True)
    c.require(q.is_file() and 'ENGINE_V17_VARS: implementation=python' in text and
              'implementation=bash_fallback' not in text, 'Trial did not use Python; no speed claim allowed')
    r=c.read(q); fields=(diag/'generator_input.bin').read_bytes().split(b'\0')
    c.require(len(fields)==4 and r['issue_sha256']==hashlib.sha256(fields[1]).hexdigest(),
              'Python did not convert actual current Make input')
    c.require(r['implementation']=='python' and r['fresh_make_input'], 'Unknown serializer evidence')
    c.require(set(r['output_sha256'])=={'.sh','.tcl','.gdb'}, 'Missing serializer output hashes')
    for ext,digest in r['output_sha256'].items():
        target=diag/('vars.recorded'+ext)
        c.require(digest is not None and c.sha(target)==digest, 'Actual serializer output bytes differ')
    return dict(mode=mode, actual_implementation='python', fresh_make_input=True,
                all_output_hashes_verified=True, conversion_seconds=r['conversion_seconds'])


if __name__=='__main__':
    if len(sys.argv)!=5 or sys.argv[1]!='generate':
        raise ValueError('Use serial_vars17.py generate vars FLOW_ROOT ORFS_ROOT')
    sys.exit(generate(*sys.argv[2:]))
