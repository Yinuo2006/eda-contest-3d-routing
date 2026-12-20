"""Run unchanged read-only checkers concurrently; replay each original CLI result."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import statistics
import common as c
import finalize_results

ROLES = ('control', 'parallel')
LABELS = ('layer', 'diagnosis')
LIMITS = dict(OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
              NUMEXPR_NUM_THREADS='1')

# Keep the existing exact argv/output/code capture, but dispatch both real
# checker commands in one wait-only coordinator. The second Tcl call consumes
# only its own saved result. Original Tcl exec still handles stdout/stderr,
# newline stripping, failures and signals from the replay process.
DISPATCH = '''  set actual_command $command
  if {$::env(ENGINE_V28_CHECK_SCHEDULE) eq {control}} {
    # Exact v27 live subprocess call; no coordinator/replay overhead in control.
  } elseif {$label eq {layer}} {
    set diagnosis_command [uplevel 1 {list python3 $diag_py $results_dir --strict --top 50 --max-cc-rects $max_cc}]
    set actual_command [concat [list python3 $::env(ENGINE_TOOL_ROOT)/check28.py run $::env(ENGINE_V28_CHECK_SCHEDULE) [file join $::env(CAL_DIAG) checkpair28] [llength $command]] $command $diagnosis_command]
  } elseif {$label eq {diagnosis}} {
    set actual_command [list python3 $::env(ENGINE_TOOL_ROOT)/check28.py replay [file join $::env(CAL_DIAG) checkpair28] diagnosis]
  } else {error "Unexpected V28 checker label: $label"}
  set check_begin [clock microseconds]
  set code [catch {exec {*}$actual_command} result options]
  set check_end [clock microseconds]
  set trace [open [file join $::env(CAL_DIAG) check28_${label}.tsv] {WRONLY CREAT EXCL}]
  puts $trace "$check_begin\t$check_end"
  close $trace'''


def order(n):
    c.require(n in (1, 2, 3), 'Unexpected V28 round')
    return ROLES if n % 2 else ROLES[::-1]


def instrument(text):
    anchor = '  set code [catch {exec {*}$command} result options]'
    c.require(text.count(anchor) == 1, 'Unknown complete live-check dispatcher')
    return text.replace(anchor, DISPATCH)


def run(mode, directory, commands):
    c.require(mode in ROLES and set(commands) == set(LABELS), 'Invalid checker schedule')
    directory = Path(directory)
    directory.mkdir()  # A fresh entry, never a persisted result cache.
    env = dict(os.environ, **LIMITS)
    started = time.time_ns()
    rows, active = {}, {}
    overlap_alive = False

    def launch(label):
        argv = commands[label]
        c.require(argv and all(isinstance(x, str) for x in argv), 'Invalid checker argv')
        out = (directory/(label+'.stdout')).open('xb')
        err = (directory/(label+'.stderr')).open('xb')
        begin = time.time_ns()
        try:
            process = subprocess.Popen(argv, env=env, stdout=out, stderr=err)
        except BaseException:
            out.close(); err.close()
            raise
        active[label] = (process, out, err)
        rows[label] = dict(argv=argv, pid=process.pid, start_unix_ns=begin,
                           thread_limits=LIMITS)

    def join(label):
        process, out, err = active[label]
        try:
            code = process.wait()
        finally:
            out.close(); err.close()
        row = rows[label]
        row.update(returncode=code, end_unix_ns=time.time_ns())
        row['stdout_sha256'] = c.sha(directory/(label+'.stdout'))
        row['stderr_sha256'] = c.sha(directory/(label+'.stderr'))
        c.dump(directory/(label+'.json'), row)
        del active[label]

    try:
        launch('layer')
        if mode == 'parallel':
            launch('diagnosis')
            overlap_alive = all(active[k][0].poll() is None for k in LABELS)
        join('layer')
        if mode == 'control':
            # Tcl exec treats stderr as an error even with a zero exit code.
            if rows['layer']['returncode'] == 0 and not (directory/'layer.stderr').stat().st_size:
                launch('diagnosis')
        if 'diagnosis' in active:
            join('diagnosis')
        c.dump(directory/'schedule.json', dict(mode=mode, commands=commands,
            start_unix_ns=started, end_unix_ns=time.time_ns(), checks=rows,
            fresh_results_only=True, modifies_design=False, both_processes_alive=overlap_alive))
    finally:
        # Do not leave another checker alive if launch/join itself fails.
        for process, out, err in active.values():
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill(); process.wait()
            out.close(); err.close()


def replay(directory, label):
    c.require(label in LABELS, 'Unknown replay label')
    directory = Path(directory)
    row = c.read(directory/(label+'.json'))
    for extension in ('stdout', 'stderr'):
        c.require(c.sha(directory/(label+'.'+extension)) == row[extension+'_sha256'],
                  'Saved checker output changed')
    sys.stdout.buffer.write((directory/(label+'.stdout')).read_bytes())
    sys.stderr.buffer.write((directory/(label+'.stderr')).read_bytes())
    sys.stdout.buffer.flush(); sys.stderr.buffer.flush()
    code = row['returncode']
    if code < 0:
        # Preserve Tcl's CHILDKILLED handling, not a fabricated success/exit code.
        os.kill(os.getpid(), -code)
        raise RuntimeError('Checker signal could not be replayed')
    return code


def proof(root, role):
    root = Path(root); directory = root/'diagnostics/checkpair28'
    spans={label:[int(x) for x in (root/'diagnostics'/('check28_'+label+'.tsv')).read_text().split()] for label in LABELS}
    if role == 'control':
        c.require(spans['layer'][1] <= spans['diagnosis'][0], 'Original control is not serial')
        result=dict(status='success',mode=role,complete_original_argv=True,
            both_checks_completed_before_PASS=True, finalizer_threads=6, maximum_checker_processes=1,
            full_validation_wall_seconds=(spans['diagnosis'][1]-spans['layer'][0])/1e6,
            exact_original_control_subprocesses=True, no_persistent_cache=True, tcl_spans=spans)
        gate=dict(x.split('\t') for x in (root/'diagnostics/tail26_parent.tsv').read_text().splitlines())
        c.require(int(gate['gate_PASS'])>=spans['diagnosis'][1], 'Control released before diagnosis')
        c.require((root/'work/flow/scripts_3D/global_route_die_by_die.tcl').read_text().count(DISPATCH)==1,'Control dispatcher differs')
        c.dump(root/'checkpair28_proof.json',result)
        return result
    row = c.read(directory/'schedule.json')
    c.require(role in ROLES and row['mode'] == role and row['fresh_results_only'] and
              not row['modifies_design'], 'Unexpected V28 schedule')
    c.require(set(row['checks']) == set(LABELS), 'A full checker was skipped')
    for label in LABELS:
        observed = c.read(directory/(label+'.json'))
        expected = (root/'diagnostics/guide_checks'/(label+'.args')).read_text().splitlines()
        c.require(observed == row['checks'][label] and observed['argv'] == expected,
                  'Actual checker command/result differs')
        c.require(observed['thread_limits'] == LIMITS and observed['returncode'] == 0,
                  'Actual checker limits/status differ')
        for extension in ('stdout', 'stderr'):
            c.require(c.sha(directory/(label+'.'+extension)) == observed[extension+'_sha256'],
                      'Actual checker output bytes differ')
    layer, diagnosis = (row['checks'][x] for x in LABELS)
    if role == 'control':
        c.require(diagnosis['start_unix_ns'] >= layer['end_unix_ns'], 'Control is not serial')
    else:
        # End timestamps are wait observations; also require both child processes
        # to have been observed alive together just after the second launch.
        c.require(layer['start_unix_ns'] <= diagnosis['start_unix_ns'] < layer['end_unix_ns'],
                  'Parallel checker launch did not overlap')
        c.require(row['both_processes_alive'], 'Both checker children were not observed alive together')
    gate = dict(x.split('\t') for x in (root/'diagnostics/tail26_parent.tsv').read_text().splitlines())
    c.require(int(gate['gate_PASS'])*1000 >= row['end_unix_ns'], 'Finalizer released before both checks')
    script = (root/'work/flow/scripts_3D/global_route_die_by_die.tcl').read_text()
    c.require(script.count(DISPATCH) == 1, 'Actual validation dispatcher differs')
    result = dict(status='success', mode=role, complete_original_argv=True,
        both_checks_completed_before_PASS=True, finalizer_threads=6,
        maximum_checker_processes=2 if role == 'parallel' else 1,
        full_validation_wall_seconds=(row['end_unix_ns']-row['start_unix_ns'])/1e9,
        checks=row['checks'], no_persistent_cache=True)
    c.dump(root/'checkpair28_proof.json', result)
    return result


def timings(rounds):
    good = [rd for rd in rounds if all(rd['arms'].get(k, {}).get('status') == 'success' and
        rd['arms'][k].get('equivalence', {}).get('equivalent') for k in ROLES) and
        rd.get('pair_checks', {}).get('parallel', {}).get('equal')]
    result = finalize_results.timings(good, 'parallel')
    for pair in result['pairs']:
        pair['saved_seconds'] = pair['control_entry']-pair['trial_entry']
    if good:
        result['median_paired_saved_seconds'] = statistics.median(x['saved_seconds'] for x in result['pairs'])
        result['validation_wall_medians'] = {k: statistics.median(
            rd['arms'][k]['checkpair_audit']['full_validation_wall_seconds'] for rd in good) for k in ROLES}
    return {'concurrent_validation': result}


if __name__ == '__main__':
    if len(sys.argv) >= 7 and sys.argv[1] == 'run':
        n = int(sys.argv[4]); args = sys.argv[5:]
        c.require(0 < n < len(args), 'Missing complete checker argv')
        run(sys.argv[2], sys.argv[3], dict(layer=args[:n], diagnosis=args[n:]))
        sys.exit(replay(sys.argv[3], 'layer'))
    c.require(len(sys.argv) == 4 and sys.argv[1] == 'replay', 'Use run MODE DIR N ARGV... or replay DIR LABEL')
    sys.exit(replay(sys.argv[2], sys.argv[3]))
