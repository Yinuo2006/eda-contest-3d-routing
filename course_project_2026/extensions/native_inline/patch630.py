"""Instrument private copies; optionally omit the two post-route guide self-checks.

Routing, construction guards, resource policy, and final output operations remain.
Disabled checks are recorded as disabled, never as successful validation.
"""
from pathlib import Path


TIMING = '''
def research_timings630(live):
    import csv
    d=live/'diagnostics'
    def events(p):
        return {k:int(v) for k,v in (s.split('\\t') for s in p.read_text().splitlines())}
    parent=events(d/'tail26_parent.tsv');child=events(d/'tail26_child.tsv')
    values=dict(check_span_seconds=(parent['checks_end']-parent['checks_begin'])/1e6,
        gate_wait_seconds=max(0,(child['release_seen']-child['import_complete'])/1e6),
        load_before_import_seconds=(child['before_read_guides']-parent['spawn_begin'])/1e6,
        import_seconds=(child['import_complete']-child['before_read_guides'])/1e6,
        checks_begin_before_import=parent['checks_begin']<=child['before_read_guides'])
    spans={}
    for p in sorted((d/'profile').glob('process_*.tsv')):
        for row in csv.reader(p.open(),delimiter='\\t'):
            if row[0] in ('fused_def','fused_cts_write','global_route_bottom','global_route_upper','merge_guides','guide_validation','finalize_write_db'):
                assert int(row[2])==0
                spans.setdefault(row[0],[]).append(float(row[1]))
    values['named_spans_seconds']=spans
    return values
'''

COLLECT = '''"""Explicit proof of disabled optional guide self-checks in research."""
from pathlib import Path
import common as c
def collect(output):
    d=Path(output)/'diagnostics'
    assert not (d/'check29.tsv').exists()
    assert not (d/'guide_checks/layer.code').exists()
    assert not (d/'guide_checks/diagnosis.code').exists()
    assert (d/'tail26.gate').read_text().strip()=='READY'
    result=dict(full_original_checks_retained=False,optional_guide_checks_disabled=True,
        validation_pass_claimed=False,final_ODB_requires_completed_import=True,
        original_inputs_modified=False,case_specific_policy=False,maximum_CPU_budget=8)
    c.dump(d/'pipeline386.json',result)
    return result
'''


def once(text, old, new):
    assert text.count(old) == 1, old[:100]
    return text.replace(old, new)


def apply(program, profile):
    program=Path(program);src=program/'src'
    assert profile in ('control','no_checks','no_checks8')
    p=src/'scratch_entry185.py';s=p.read_text('utf8')
    s=once(s,'        row=c.read(live/\'entry_record74.json\')',
           "        row=c.read(live/'entry_record74.json')\n        if code==0:evidence['research630']=research_timings630(live)")
    s += TIMING
    p.write_text(s,encoding='utf8')
    if profile=='control':
        return
    p=src/'tail26.tcl';s=p.read_text('utf8')
    s=once(s,'  set code [catch {uplevel 1 $script} result opts]',
           '  set code 0\n  set result {}\n  set opts [dict create -code 0 -level 0]\n  puts "RESEARCH630_OPTIONAL_GUIDE_CHECKS_DISABLED=1"')
    s=once(s,'if {$code == 0} {gate PASS}', 'if {$code == 0} {gate READY}')
    s=once(s,'if {$value ne {PASS}}', 'if {$value ne {READY}}')
    p.write_text(s,encoding='utf8')
    (src/'pipeline386.py').write_text(COLLECT,encoding='utf8')
    if profile=='no_checks8':
        p=src/'tail26.py';s=p.read_text('utf8')
        s=once(s,"'finalize_die_by_die_grt.tcl':8 if mode=='control' else 6}",
               "'finalize_die_by_die_grt.tcl':8}")
        p.write_text(s,encoding='utf8')
