# Original Liberty/SDC metadata; called once, before construction and routing.
namespace eval ::async272 {}
proc ::async272::run {} {
 if {[info exists ::async272::active]} {error ASYNC272_DUPLICATE_ORIGINAL_SCAN}
 set ::async272::active [grt::async_policy272 $::env(CAL_DIAG)/async272.tsv]
 if {$::async272::active} {
  set ::env(ENGINE_V129_M2) stock
  unset -nocomplain ::env(ENGINE_V139_REGION) ::env(ENGINE_V180_ADAPTIVE)
 }
 puts "ENGINE_ASYNC272 active=$::async272::active fast_pattern=retained original_SDC=unchanged"
}
