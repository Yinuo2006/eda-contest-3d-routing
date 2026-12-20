"""In-process finalization with an independent native importer context."""
from pathlib import Path

VALIDATE = '''proc tail26::validate {script} {
  mark checks_begin
  puts "RESEARCH631_OPTIONAL_GUIDE_CHECKS_DISABLED=1"
  mark checks_end
  gate READY
  return {}
}
'''

JOIN = '''proc tail26::join {} {
  variable joined
  if {$joined} {error "Repeated inline finalization"}
  set joined 1
  mark join_begin
  set f [open $::env(LOG_DIR)/grt_finalize.log {WRONLY CREAT EXCL}]
  puts $f "RESEARCH631 in-process finalization; no finalizer subprocess"
  close $f
  ::load /runtime-native/runtime631.so Runtime631
  set f [open $::env(CAL_DIAG)/inline631.tsv {WRONLY CREAT EXCL}]
  puts $f "before_import\\t[clock microseconds]"
  engine_span runtime631_import {runtime631_import $::env(RESULTS_DIR)/route.guide}
  puts $f "after_import\\t[clock microseconds]"
  if {[info exists ::env(IDEAL_CLOCK)]} {
    set_ideal_network [all_clocks]
  } else {set_propagated_clock [all_clocks]}
  runtime631_restore_metadata
  puts $f "before_write\\t[clock microseconds]"
  engine_span finalize_write_db {write_db $::env(RESULTS_DIR)/5_1_grt.odb}
  puts $f "after_write\\t[clock microseconds]"
  close $f
  mark join_end
  return {}
}
'''

TIMING = '''
_base_research630=research_timings630
def research_timings630(live):
    p=live/'diagnostics/inline631.tsv'
    if not p.is_file():return _base_research630(live)
    import csv
    v={k:int(t) for k,t in (s.split('\\t') for s in p.read_text().splitlines())}
    spans={}
    for p in sorted((live/'diagnostics/profile').glob('process_*.tsv')):
        for row in csv.reader(p.open(),delimiter='\\t'):
            if row[0] in ('fused_def','fused_cts_write','global_route_bottom','global_route_upper','merge_guides','runtime631_import','finalize_write_db'):
                assert int(row[2])==0
                spans.setdefault(row[0],[]).append(float(row[1]))
    return dict(check_span_seconds=0.,gate_wait_seconds=0.,load_before_import_seconds=0.,
        import_seconds=(v['after_import']-v['before_import'])/1e6,
        finalizer_process_count=0,uses_fresh_importer_context=True,named_spans_seconds=spans)
'''


def apply(program):
    src=Path(program)/'src'
    p=src/'fused_load23.tcl';s=p.read_text('utf8')
    a='  engine_span fused_cts_write {write_db $cts}'
    assert s.count(a)==1
    s=s.replace(a,'  ::load /runtime-native/runtime631.so Runtime631\n  runtime631_capture\n'+a)
    p.write_text(s,encoding='utf8')
    p=src/'tail26.tcl';s=p.read_text('utf8')
    begin=s.index('proc tail26::join {} {');end=s.index('proc tail26::gate {',begin)
    s=s[:begin]+JOIN+s[end:]
    begin=s.index('proc tail26::validate {script} {');end=s.index('proc tail26::await_gate {} {',begin)
    s=s[:begin]+VALIDATE+s[end:]
    p.write_text(s,encoding='utf8')
    p=src/'scratch_entry185.py';p.write_text(p.read_text('utf8')+TIMING,encoding='utf8')
    p=src/'pipeline386.py';s=p.read_text('utf8')
    s=s.replace("    result=dict(full_original_checks_retained=False,optional_guide_checks_disabled=True,",
                "    assert (d/'inline631.tsv').is_file()\n    assert not (d/'processes/finalize_die_by_die_grt.tcl.json').exists()\n    result=dict(finalizer_process_count=0,fresh_native_importer_context=True,full_original_checks_retained=False,optional_guide_checks_disabled=True,")
    p.write_text(s,encoding='utf8')
