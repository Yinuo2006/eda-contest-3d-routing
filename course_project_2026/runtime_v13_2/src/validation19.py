"""Integrate the v18-equivalent strict parser into a fresh private GRT flow."""
import hashlib
import os
from pathlib import Path
import common as c
import check_patch18

MODES = ('control', 'selected_rects')
REL = 'scripts_3D/diagnose_guide_connectivity.py'
HELPERS = ('diagnose_guide_connectivity.py', 'check_2d_net_guide_layers.py',
           'mol_hbt_common.py', 'mol_layer_share_common.py')


def install(flow, diag, mode):
    flow = Path(flow); diag = Path(diag)
    c.require(mode in MODES, 'Unknown V19 validation mode')
    c.require(not (flow/REL).is_symlink(), 'Checker must be a private copy before patching')
    expected = c.read(c.HERE/'reference_checks19.json')['checks_sha256']
    before = {}
    for name in HELPERS:
        p = flow/'scripts_3D'/name
        c.require(c.sha(p) == expected[name] == c.sha(c.HERE/'reference_checks'/name),
                  'Installed checker/helper differs: '+name)
        before[name] = c.sha(p)
    source = (flow/REL).read_text('utf-8')
    if mode == 'selected_rects':
        with (flow/REL).open('w', encoding='utf-8', newline='\n') as stream:
            stream.write(check_patch18.rewrite(source))
    record = dict(mode=mode, before_sha256=before, after_sha256=c.sha(flow/REL),
                  ordinary_layer_checker_unchanged=True, private_file=True,
                  all_numeric_parsing_retained=True, strict_net_set_unchanged=True)
    c.dump(diag/'validation_patch.json', record)
    return record


def instrument(text):
    # Same capture and I/O in both arms. Tcl exec's stderr/error semantics and
    # return options are preserved; never catch-and-ignore a failed checker.
    pairs = [
        ('  exec python3 $layer_check_py $results_dir/route.guide $results_dir/4_1_cts.def',
         '  engine_check19 layer [list python3 $layer_check_py $results_dir/route.guide $results_dir/4_1_cts.def]'),
        ('  exec python3 $diag_py $results_dir     --strict --top 50 --max-cc-rects $max_cc',
         '  engine_check19 diagnosis [list python3 $diag_py $results_dir --strict --top 50 --max-cc-rects $max_cc]')]
    for old, new in pairs:
        c.require(text.count(old) == 1, 'Unknown V19 live-check anchor: '+old[:90])
        text = text.replace(old, new)
    pre = '''# V19: identical command/result capture in both arms, inside entry timing.
proc engine_check19 {label command} {
  set directory [file join $::env(CAL_DIAG) guide_checks]
  file mkdir $directory
  set base [file join $directory $label]
  foreach extension {args output code} {
    if {[file exists ${base}.$extension]} {error "Repeated V19 check: $label"}
  }
  set f [open ${base}.args {WRONLY CREAT EXCL}]
  fconfigure $f -encoding utf-8 -translation lf
  foreach arg $command {puts $f $arg}
  close $f
  set code [catch {exec {*}$command} result options]
  set f [open ${base}.output {WRONLY CREAT EXCL}]
  fconfigure $f -encoding utf-8 -translation lf
  puts -nonewline $f $result
  close $f
  set f [open ${base}.code {WRONLY CREAT EXCL}]
  puts $f $code
  close $f
  puts "ENGINE_V19_CHECK kind=$label mode=$::env(ENGINE_V19_CHECK_MODE) code=$code"
  return -options $options $result
}
'''
    return pre+text


def proof(folder, mode):
    root = Path(folder); flow = root/'work/flow'; diag = root/'diagnostics'
    c.require(mode in MODES, 'Unknown V19 proof mode')
    record = c.read(diag/'validation_patch.json')
    expected = c.read(c.HERE/'reference_checks19.json')['checks_sha256']
    source = (c.HERE/'reference_checks'/check_patch18.SCRIPT).read_text('utf-8')
    wanted = (check_patch18.rewrite(source).encode() if mode == 'selected_rects'
              else (c.HERE/'reference_checks'/check_patch18.SCRIPT).read_bytes())
    c.require(record['mode'] == mode and record['before_sha256'] == expected,
              'Actual V19 installation mode/input differs')
    v27='ENGINE_V27_CHECK_MODE' in os.environ
    if v27:
        import check27
        check27.proof_sources(flow,diag,os.environ['ENGINE_V27_CHECK_MODE'])
        c.require(record['after_sha256']==hashlib.sha256(wanted).hexdigest(),'Unknown pre-V27 diagnosis source')
    else:
        c.require(not (flow/REL).is_symlink() and (flow/REL).read_bytes() == wanted and
                  c.sha(flow/REL) == record['after_sha256'], 'Actual private checker differs')
    for name in HELPERS[1:]:
        if v27 and name=='mol_hbt_common.py':continue
        c.require(c.sha(flow/'scripts_3D'/name) == expected[name], 'Checker dependency changed: '+name)
    paths = c.read(root/'submission_output/paths.json'); results = paths['RESULTS_DIR']
    scripts = (flow/'scripts').as_posix()+'/../scripts_3D/'
    commands = {
        'layer': ['python3', scripts+HELPERS[1], results+'/route.guide', results+'/4_1_cts.def'],
        'diagnosis': ['python3', scripts+HELPERS[0], results, '--strict', '--top', '50', '--max-cc-rects', '5000']}
    logs = (Path(paths['LOG_DIR'])/'5_1_grt.log').read_text('utf-8', errors='replace')
    hashes = {}; args = {}
    arm = root.resolve().as_posix()
    for label, command in commands.items():
        base = diag/'guide_checks'/label
        actual = base.with_suffix('.args').read_text('utf-8').splitlines()
        c.require(actual == command, 'Actual full guide check command differs: '+label)
        c.require(base.with_suffix('.code').read_text('utf-8').strip() == '0', 'Guide check failed: '+label)
        marker = 'ENGINE_V19_CHECK kind=%s mode=%s code=0' % (label, mode)
        c.require(logs.splitlines().count(marker) == 1, 'Live checker call marker missing/duplicated: '+label)
        # Python report titles use native Path spelling; Tcl arguments use '/'.
        # Both are literal spellings of this same fresh arm, not value filters.
        data = base.with_suffix('.output').read_bytes()
        for spelling in (str(root.resolve()), arm):
            data = data.replace(spelling.encode(), b'<ARM>')
        hashes[label] = hashlib.sha256(data).hexdigest()
        args[label] = [x.replace(arm, '<ARM>') for x in actual]
    c.require(b'STRICT PASS: all HBT split net guides are die-local and HBT-connected' in
              (diag/'guide_checks/diagnosis.output').read_bytes(), 'Strict success output missing')
    result = dict(mode=mode, all_live_checks_verified=True, commands=args, output_sha256=hashes,
                  ordinary_layer_checker_unchanged=True, strict_check_retained=True,
                  normalization='only literal absolute fresh arm directory to <ARM>')
    c.dump(diag/'validation_proof.json', result)
    return result


def compare(left, right, output):
    keys = ('commands', 'output_sha256', 'all_live_checks_verified',
            'ordinary_layer_checker_unchanged', 'strict_check_retained')
    different = [k for k in keys if left.get(k) != right.get(k)]
    record = dict(equal=not different, different_fields=different,
                  control=left, trial=right)
    c.dump(output, record)
    c.require(not different, 'Paired complete live guide checks differ: '+repr(different))
    return record
