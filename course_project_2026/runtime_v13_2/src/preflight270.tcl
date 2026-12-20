# Metadata-only admission before full HBT/geometry expansion. Owned scalars only.
namespace eval ::preflight270 {}
proc ::preflight270::run {} {
 variable candidates;variable selected;variable scanned;variable eligible
 uplevel #0 [list source $::env(ENGINE_TOOL_ROOT)/port_feed269.tcl]
 grt::write_structural_candidates192 $::env(CAL_DIAG)/structural192.tsv
 set f [open $::env(CAL_DIAG)/structural192.tsv r];set candidates {}
 try {
  lassign [split [gets $f] "\t"] marker scanned eligible
  if {$marker ne {#}} {error PREFLIGHT270_INVALID_NATIVE_HEADER}
  while {[gets $f line]>=0} {
   lassign [split $line "\t"] nn span n
   lappend candidates [list [expr {$span*sqrt($n-1)}] $nn {} {} {} $n]
  }
 } finally {close $f}
 if {[llength $candidates]!=$eligible} {error PREFLIGHT270_INCOMPLETE_NATIVE_CENSUS}
 set selected [::port269::filter $candidates [ord::get_db_block]]
 return [llength $selected]
}
