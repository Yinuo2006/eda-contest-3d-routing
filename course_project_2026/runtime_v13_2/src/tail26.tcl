# A private guide import may overlap checks. All final writes require PASS.
namespace eval tail26 {variable channel {}; variable joined 0}
proc tail26::mark {event} {
  set role parent
  if {[info exists ::env(ENGINE_V26_FINALIZER)] && $::env(ENGINE_V26_FINALIZER) eq {1}} {set role child}
  set f [open [file join $::env(CAL_DIAG) tail26_${role}.tsv] a]
  puts $f "$event\t[clock microseconds]"
  close $f
}
proc tail26::join {} {
  variable channel
  variable joined
  if {$channel eq {} || $joined} {error "Missing/repeated V26 finalizer barrier"}
  mark join_begin
  set joined 1
  set saved $channel
  set channel {}
  set code [catch {close $saved} result opts]
  mark join_end
  return -options $opts $result
}
proc tail26::gate {value} {
  set pending [file join $::env(CAL_DIAG) tail26.gate.pending]
  set f [open $pending {WRONLY CREAT EXCL}]
  puts $f $value
  close $f
  mark gate_$value
  # The child must never observe an empty or partially written gate file.
  file rename $pending [file join $::env(CAL_DIAG) tail26.gate]
}
proc tail26::validate {script} {
  variable channel
  if {$::env(ENGINE_V26_TAIL_MODE) eq {preload6}} {
    set pass_script $::env(SCRIPTS_DIR)/../scripts_3D/finalize_die_by_die_grt.tcl
    set log $::env(LOG_DIR)/grt_finalize.log
    if {$channel ne {} || [file exists [file join $::env(CAL_DIAG) tail26.gate]]} {error "Repeated V26 preload"}
    mark spawn_begin
    engine_span finalize_preload_spawn {
      set channel [open [concat [list |] [list [openroad_exe] -exit -no_init $pass_script] [list > $log 2>@1]] w]
    }
    mark spawn_end
  }
  mark checks_begin
  set code [catch {uplevel 1 $script} result opts]
  mark checks_end
  if {$::env(ENGINE_V26_TAIL_MODE) eq {preload6}} {
    if {$code == 0} {gate PASS} else {gate FAIL;catch {join}}
  }
  # Preserve exact checker failure code/options even if the child also fails.
  return -options $opts $result
}
proc tail26::await_gate {} {
  if {$::env(ENGINE_V26_TAIL_MODE) eq {preload6}} {mark import_complete} else {mark load_complete}
  if {$::env(ENGINE_V26_TAIL_MODE) eq {preload6}} {
    set gate [file join $::env(CAL_DIAG) tail26.gate]
    set limit [expr {[clock milliseconds]+$::env(ENGINE_ROUTE_TIMEOUT)*1000}]
    engine_span finalize_gate_wait {
      while {![file exists $gate]} {
        if {[clock milliseconds]>$limit} {error "V26 timed out waiting for checks"}
        after 50
      }
      set f [open $gate r]
      set value [string trim [read $f]]
      close $f
      if {$value ne {PASS}} {error "V26 checks rejected guide import"}
    }
    mark release_seen
  }
  if {$::env(ENGINE_V26_TAIL_MODE) eq {preload6}} {mark publication_allowed} else {mark before_read_guides}
}
