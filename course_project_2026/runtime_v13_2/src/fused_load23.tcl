# Fresh DEF import in the BOTTOM routing process only. Upper and finalizer stay isolated.
# load.tcl must already have supplied read_sdc_compat. No saved path/STA handles.
namespace eval fused23 {}
proc fused23::load {} {
  if {$::env(ENGINE_V23_IMPORT_MODE) ne "fused"} {error "Unexpected inline import mode"}
  if {[info exists ::standalone] && !$::standalone} {error "Inline import requires a fresh process"}
  set cts $::env(RESULTS_DIR)/4_cts.odb
  if {[file exists $cts]} {error "Inline import refuses an existing CTS ODB"}
  foreach name {4_1_cts.def 4_cts.sdc} {
    if {![file isfile $::env(RESULTS_DIR)/$name]} {error "Missing original input: $name"}
  }
  # Original bottom load_design reads Liberty before the design. Retain that order.
  # The design now comes directly from LEF/DEF, instead of a preceding load_cts process.
  engine_span fused_liberty {source $::env(SCRIPTS_DIR)/read_liberty.tcl}
  engine_span fused_lefs {
    set all_lefs [concat $::env(TECH_LEF) $::env(SC_LEF) $::env(ADDITIONAL_LEFS)]
    foreach lef_file $all_lefs {read_lef $lef_file}
  }
  engine_span fused_def {read_def $::env(RESULTS_DIR)/4_1_cts.def}
  # Upper and finalizer each read this fresh checkpoint in their own process.
  # It can contain Liberty pin annotations; CTS-byte equality is NOT assumed.
  set ::mls90_sdc_loaded 0
  if {$::env(ENGINE_V90_MLS) ne {off}} {
    engine_span mls90_constrained_sdc {read_sdc_compat $::env(RESULTS_DIR)/4_cts.sdc}
    set ::mls90_sdc_loaded 1
    uplevel #0 [list source $::env(ENGINE_TOOL_ROOT)/async272.tcl]
    engine_span async272_metadata {::async272::run}
    uplevel #0 [list source $::env(ENGINE_TOOL_ROOT)/mls90.tcl]
    engine_span mls90_select_apply {::mls90::apply}
    if {[llength [info commands ::mls_clock371::write]]} {::mls_clock371::write $::env(CAL_DIAG)/clock371.tsv}
  }
  engine_span fused_cts_write {write_db $cts}
  engine_span fused_sdc {if {!$::mls90_sdc_loaded} {read_sdc_compat $::env(RESULTS_DIR)/4_cts.sdc}}
  engine_span fused_derate {
    if {[file exists $::env(PLATFORM_DIR)/derate.tcl]} {source $::env(PLATFORM_DIR)/derate.tcl}
  }
  engine_span fused_rc {source $::env(PLATFORM_DIR)/setRC.tcl}
  puts "ENGINE_V23_FUSED_IMPORT: original_DEF=1 separate_load_cts=0 bottom_read_db=0 checkpoint_written=1"
}
