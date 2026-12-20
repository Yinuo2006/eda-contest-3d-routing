# Fresh constrained input only. One pair per original net. No STA Path reuse.
namespace eval mls90 {}
proc mls90::apply {} {
  if {[info exists ::async272::active] && $::async272::active} {
    set f [open $::env(CAL_DIAG)/mls264_skipped.txt {WRONLY CREAT EXCL}]
    puts $f asynchronous_resource_protection;close $f
    return
  }
  # Renaming a target must not invalidate explicit internal-net selectors.
  set sf [open $::env(RESULTS_DIR)/4_cts.sdc r]
  try {set sdc269 [read $sf]} finally {close $sf}
  if {[regexp {(^|[^[:alnum:]_])(get_nets|get_hier_nets)([^[:alnum:]_]|$)} $sdc269]} {
    set f [open $::env(CAL_DIAG)/mls264_skipped.txt {WRONLY CREAT EXCL}]
    puts $f internal_net_constraints;close $f
    return
  }
  # Complete structural census only. No case-name, historical result or STA.
  set gatefile $::env(CAL_DIAG)/mls264_gate.tsv
  grt::apply_cone261 safe $gatefile
  set gf [open $gatefile r]
  try {set keys [split [gets $gf] "\t"];set vals [split [gets $gf] "\t"]} finally {close $gf}
  set gate [dict create];foreach k $keys v $vals {dict set gate $k $v}
  if {![dict get $gate root_census_complete]} {error MLS264_INCOMPLETE_ROOT_CENSUS}
  if {[dict get $gate roots]==0 || [dict get $gate maximum_signal_term_count]>4097} {
    set f [open $::env(CAL_DIAG)/mls264_skipped.txt {WRONLY CREAT EXCL}]
    puts $f structural_fallback;close $f
    puts "MLS264_FALLBACK roots=[dict get $gate roots]"
    return
  }
  ::mls90::load_helpers
  unset -nocomplain ::v172_canonical_def
  if {!$::mls90_sdc_loaded} {error "MLS90 requires original SDC before clock exclusion"}
  set mode $::env(ENGINE_V90_MLS)
  if {$mode ni {pair1 pair4 wide4 return8}} {error "Invalid MLS90 application mode"}
  file copy $::env(RESULTS_DIR)/4_1_cts.def $::env(CAL_DIAG)/mls90_original.def
  uplevel #0 [list source $::env(ENGINE_TOOL_ROOT)/preflight270.tcl]
  set count270 [::v172::phase metadata_admission270 {::preflight270::run}]
  if {$count270==0} {
    set f [open $::env(CAL_DIAG)/mls264_skipped.txt {WRONLY CREAT EXCL}]
    if {$::port269::detected_roots>$::env(ENGINE_V196_BUDGET)} {puts $f multiple_roots_over_planning_budget} else {puts $f no_port_fed_cohort}
    close $f
    return
  }
  set hcount270 [::v172::phase hbt_inventory {::hbt82::inventory}]
  if {$hcount270<1 || !$::hbt82::compatible270} {
    set f [open $::env(CAL_DIAG)/mls264_skipped.txt {WRONLY CREAT EXCL}]
    puts $f unsupported_native_HBT_geometry;close $f
    return
  }
  set eligible269 [::v172::phase structural_inventory {::mls87::inventory}]
  if {$eligible269==0} {
    set f [open $::env(CAL_DIAG)/mls264_skipped.txt {WRONLY CREAT EXCL}]
    if {[info exists ::port269::detected_roots] && $::port269::detected_roots>$::env(ENGINE_V196_BUDGET)} {puts $f multiple_roots_over_planning_budget} else {puts $f no_port_fed_cohort}
    close $f
    return
  }
  ::v172::phase select_python {puts [exec python3 -B $::env(ENGINE_TOOL_ROOT)/mls90.py $::env(CAL_DIAG) $mode]}
  set ::env(CAL_PLAN_TCL) $::env(CAL_DIAG)/mls90_plan.tcl
  try {
    if {$::env(ENGINE_V117_BATCH_GUARD) ne "on"} {error "Joint MLS119 requires complete batch guard"}
    uplevel #0 [list source $::env(ENGINE_TOOL_ROOT)/construction_guard/strict.tcl]
    # The die classifier reads this private DEF; public input is never rewritten.
    set canonical [file normalize [file join $::env(RESULTS_DIR) 4_1_cts.def]]
    if {![info exists ::v172_canonical_def] || $::v172_canonical_def ne $canonical
        || ![file isfile $canonical] || [file size $canonical]<=0} {
      error "V172: batch did not write the canonical private DEF"
    }
    puts "ENGINE_V90_MLS mode=$mode nets=[llength [dict get $::auto_mls_plan groups]] added_HBTs=[dict get $::auto_mls_plan actual_added_hbts]"
    if {[llength [dict get $::auto_mls_plan groups]]} {
      set af [open $::env(CAL_DIAG)/mls270_active.txt {WRONLY CREAT EXCL}]
      puts $af 1;close $af
    }
  } finally {
    unset ::env(CAL_PLAN_TCL)
  }
}

proc mls90::load_helpers {} {
  uplevel #0 [list source $::env(ENGINE_TOOL_ROOT)/targeted_pin172.tcl]
  uplevel #0 [list source $::env(ENGINE_TOOL_ROOT)/hbt82.tcl]
  uplevel #0 [list source $::env(ENGINE_TOOL_ROOT)/mls87.tcl]
}
