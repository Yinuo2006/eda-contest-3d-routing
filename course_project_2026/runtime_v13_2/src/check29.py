"""Native Tcl checker scheduling, complete evidence, and matched-entry analysis."""
from pathlib import Path
import statistics
import common as c
import check28
import finalize_results

ROLES = ('control', 'native')
BRANCH = '''  if {$::env(ENGINE_V29_CHECK_DISPATCH) eq {native}} {
    set check_begin [clock microseconds]
    if {$label eq {layer}} {
      set diagnosis_command [uplevel 1 {list python3 $diag_py $results_dir --strict --top 50 --max-cc-rects $max_cc}]
      check29::start $command $diagnosis_command
    }
    set code [catch {check29::result $label $command} result options]
    set check_end [clock microseconds]
    set trace [open [file join $::env(CAL_DIAG) check28_${label}.tsv] {WRONLY CREAT EXCL}]
    puts $trace "$check_begin\t$check_end"
    close $trace
  } else {
'''


def order(n):
    c.require(n in (1, 2, 3), 'Unexpected V29 round')
    return ROLES if n % 2 else ROLES[::-1]


def instrument(text):
    c.require(text.count(check28.DISPATCH) == 1, 'Unknown frozen v28 dispatcher')
    body = BRANCH+check28.DISPATCH+'\n  }'
    return ('source $::env(ENGINE_TOOL_ROOT)/check29.tcl\n'+text).replace(check28.DISPATCH, body)


def events(path):
    rows = []
    for line in Path(path).read_text('utf8').splitlines():
        fields = line.split('\t')
        c.require(len(fields) == 5, 'Malformed native checker event')
        event, label, stamp, pid, status = fields
        rows.append(dict(event=event, label=label, unix_microseconds=int(stamp), pid=pid, status=status))
    c.require(all(a['unix_microseconds'] <= b['unix_microseconds'] for a, b in zip(rows, rows[1:])),
              'Non-monotone checker event clock')
    return rows


def proof(root, role):
    root = Path(root)
    c.require(role in ROLES, 'Unknown V29 role')
    script = (root/'work/flow/scripts_3D/global_route_die_by_die.tcl').read_text()
    c.require(script.count(BRANCH) == 1 and script.count(check28.DISPATCH) == 1 and
              script.count('source $::env(ENGINE_TOOL_ROOT)/check29.tcl') == 1, 'Installed dispatcher differs')
    if role == 'control':
        row = check28.proof(root, 'parallel')
        row['mode'] = role
        row['implementation'] = 'v28_python_parallel'
        return row
    directory = root/'diagnostics/checknative29'
    rows = events(root/'diagnostics/check29.tsv')
    want = [('begin', 'schedule'), ('launch', 'layer'), ('launch', 'diagnosis'),
            ('wait_begin', 'layer'), ('wait_end', 'layer'),
            ('wait_begin', 'diagnosis'), ('wait_end', 'diagnosis'),
            ('end', 'schedule'), ('consume', 'layer'), ('consume', 'diagnosis')]
    c.require([(x['event'], x['label']) for x in rows] == want, 'Incomplete native checker schedule')
    for label in check28.LABELS:
        argv = (directory/(label+'.argv')).read_bytes()
        c.require(argv == (root/'diagnostics/guide_checks'/(label+'.args')).read_bytes(),
                  'Actual native checker argv differs: '+label)
        c.require(all(x['status'] == '0' for x in rows if x['label'] == label and
                      x['event'] in ('wait_end', 'consume')), 'A native checker failed')
        c.require(dict(line.split('=',1) for line in (directory/(label+'.limits')).read_text().splitlines())
                  ==check28.LIMITS, 'Native checker thread limits differ')
    gate = dict(x.split('\t') for x in (root/'diagnostics/tail26_parent.tsv').read_text().splitlines())
    c.require(int(gate['gate_PASS']) >= rows[-1]['unix_microseconds'], 'PASS preceded complete checker consumption')
    c.require(not (root/'diagnostics/checkpair28').exists(), 'Native arm launched the old coordinator')
    spans = {label: [int(x) for x in (root/'diagnostics'/('check28_'+label+'.tsv')).read_text().split()]
             for label in check28.LABELS}
    result = dict(status='success', mode=role, implementation='native_tcl_parallel',
        complete_original_argv=True, both_checks_completed_before_PASS=True,
        maximum_checker_processes=2, finalizer_threads=6, coordinator_processes=0, replay_processes=0,
        full_validation_wall_seconds=(spans['diagnosis'][1]-spans['layer'][0])/1e6,
        child_pair_wall_seconds=(rows[7]['unix_microseconds']-rows[0]['unix_microseconds'])/1e6,
        original_raw_output_sha256={label:{ext:c.sha(directory/(label+'.'+ext))
            for ext in ('stdout','stderr')} for label in check28.LABELS},
        native_events=rows, no_persistent_cache=True)
    c.dump(root/'checknative29_proof.json', result)
    return result


def timings(rounds):
    good = [rd for rd in rounds if all(rd['arms'].get(k, {}).get('status') == 'success' and
        rd['arms'][k].get('equivalence', {}).get('equivalent') for k in ROLES) and
        rd.get('pair_checks', {}).get('native', {}).get('equal')]
    result = finalize_results.timings(good, 'native')
    for pair in result['pairs']:
        pair['saved_seconds'] = pair['control_entry']-pair['trial_entry']
    if good:
        result['median_paired_saved_seconds'] = statistics.median(x['saved_seconds'] for x in result['pairs'])
        # Full Tcl span in both arms, not the coordinator-internal timer.
        result['complete_validation_medians'] = {role:statistics.median(sum(
            p['seconds'] for p in rd['arms'][role]['profile_spans'] if p['label']=='guide_validation')
            for rd in good) for role in ROLES}
    return {'native_validation':result}
