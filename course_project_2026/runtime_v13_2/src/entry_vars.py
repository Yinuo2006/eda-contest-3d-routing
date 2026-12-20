"""Remove per-variable sed launches; keep the frozen generator's other semantics."""
import os
from pathlib import Path
import time
import common as c
import bootstrap15

CAPTURE = '''# Identical diagnostic capture in control/trial; no child process.
if [[ "${ENGINE_V8_CAPTURE_VARS:-0}" == 1 ]]; then
  [[ ! -e "${CAL_DIAG}/generator_input.bin" ]] || { echo 'Repeated generator invocation' >&2; exit 2; }
  printf '%s\\0%s\\0%s\\0' "$FLOW_HOME" "$ISSUE_VARIABLES" "$1" > "${CAL_DIAG}/generator_input.bin"
fi
'''


def optimized(text):
    pairs = [
      ('value=$(sed -e "s,${FLOW_ROOT},\\${FLOW_HOME},g" <<< "${value}")',
       "value=${value//\"$FLOW_ROOT\"/'${FLOW_HOME}'}"),
      ('value=$(sed -e "s,${ORFS_ROOT},\\${FLOW_HOME}/\\.\\.,g" <<< "${value}")',
       "value=${value//\"$ORFS_ROOT\"/'${FLOW_HOME}/..'}"),
      ('$(sed -e \'s,${FLOW_HOME},getenv("FLOW_HOME"),\' <<< ${value})',
       '${value/\'${FLOW_HOME}\'/\'getenv("FLOW_HOME")\'}'),
      ('$(sed -e \'s,${FLOW_HOME},$::env(FLOW_HOME),\' <<< ${value})',
       "${value/'${FLOW_HOME}'/'$::env(FLOW_HOME)'}"),
    ]
    for old,new in pairs:
        c.require(text.count(old)==1,'Unknown frozen generator anchor: '+old)
        text=text.replace(old,new)
    c.require('$(sed ' not in text,'Unconverted generator sed call')
    anchor='# exclude system and CI variables\n'
    c.require(text.count(anchor)==1,'Unknown frozen generator preamble')
    # Stock sed treats roots as BRE patterns and uses comma as delimiter.
    # Literal Bash replacement is equivalent on these generated safe paths.
    # Fail closed on other roots rather than silently change regex semantics.
    guard='''if [[ "$FLOW_ROOT$ORFS_ROOT" =~ [^/[:alnum:]_-] ]]; then
  echo 'Fast vars requires roots without regex/delimiter/whitespace characters' >&2
  exit 2
fi
'''
    text=text.replace(anchor,guard+'\n'+anchor)
    return text


def captured(text):
    anchor='# exclude system and CI variables\n'
    c.require(text.count(anchor)==1,'Unknown capture anchor')
    return text.replace(anchor,CAPTURE+'\n'+anchor)


def install(flow,diag,mode):
    c.require(mode in ('control','fast_vars'),'Unknown entry mode')
    target=Path(flow)/'util/generate-vars.sh'
    ref=c.HERE/'reference_flow/generate-vars.sh'
    c.require(c.sha(target)==c.sha(ref)==c.read(c.HERE/'reference_entry_v8.json')['generator_sha256'],
              'Installed generator differs from frozen image')
    c.require(not any((Path(flow)/('vars'+ext)).exists() for ext in ('.sh','.tcl','.gdb')),
              'Prepared flow must not contain historical variable outputs')
    original=ref.read_text('utf-8');text=optimized(original) if mode=='fast_vars' else original
    bootstrap_mode=os.environ.get('ENGINE_V15_BOOTSTRAP_MODE')
    if bootstrap_mode is not None:
        c.require(bootstrap_mode in bootstrap15.MODES and mode=='fast_vars','Invalid V15 generator mode')
        if bootstrap_mode=='shared_buffered':text=bootstrap15.buffered(text)
    serialization_mode=os.environ.get('ENGINE_V17_VARS_MODE')
    if serialization_mode is not None:
        import serial_vars17
        c.require(serialization_mode in serial_vars17.MODES and mode=='fast_vars' and
                  bootstrap_mode=='shared_buffered', 'Invalid V17 serialization combination')
    text=captured(text)
    if serialization_mode is not None:text=serial_vars17.wrapped(text)
    with target.open('w',encoding='utf-8',newline='\n') as f:f.write(text)
    target.chmod(target.stat().st_mode | 0o100)
    c.dump(Path(diag)/'vars_patch.json',dict(mode=mode,before=c.sha(ref),after=c.sha(target),
             external_sed_per_variable_removed=(mode=='fast_vars'),bootstrap_mode=bootstrap_mode,
             buffered_outputs=(bootstrap_mode=='shared_buffered'),serialization_mode=serialization_mode))


def run_generator(script,folder,flow,issue,stem='vars'):
    folder=Path(folder);folder.mkdir(exist_ok=False)
    env=dict(os.environ,FLOW_HOME=flow,ISSUE_VARIABLES=issue,ENGINE_V8_CAPTURE_VARS='0')
    start=time.monotonic()
    c.run(['/bin/bash',str(script),stem],folder/'generator.log',120,env=env,cwd=str(folder))
    return dict(wall_seconds=time.monotonic()-start,sha256={ext:c.sha(folder/(stem+ext)) for ext in ('.sh','.tcl','.gdb')})


def audit(diag,folder):
    """Replay actual make-expanded input outside entry timing, never old vars cache."""
    diag=Path(diag);folder=Path(folder);folder.mkdir(exist_ok=False)
    fields=(diag/'generator_input.bin').read_bytes().split(b'\0')
    c.require(len(fields)==4 and fields[-1]==b'','Invalid generator input capture')
    flow,issue,stem=(x.decode('utf-8') for x in fields[:3])
    c.require(stem=='vars','Unexpected generator basename')
    original=c.HERE/'reference_flow/generate-vars.sh'
    trial=folder/'fast_generate.sh';c.write(trial,optimized(original.read_text('utf-8')))
    a=run_generator(original,folder/'original',flow,issue)
    b=run_generator(trial,folder/'fast',flow,issue)
    c.require(a['sha256']==b['sha256'],'Generator outputs differ; no quality evaluation allowed')
    actual={ext:c.sha(diag/('vars.recorded'+ext)) for ext in ('.sh','.tcl','.gdb')}
    c.require(actual==a['sha256'],'Actual entry config differs from reference replay')
    result=dict(status='success',three_output_files_byte_equal=True,entry_vars_sh_byte_equal=True,
                actual_entry_three_outputs_byte_equal=True,actual_sha256=actual,
                original=a,fast=b,probe_excluded_from_entry=True)
    c.dump(folder/'record.json',result)
    return result
