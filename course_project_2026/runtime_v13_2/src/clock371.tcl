# Clock-network negatives avoid arrival calculation; positives retain old query.
# This is not the Liberty-only get_property is_clock flag.
namespace eval ::mls_clock371 {
  foreach name {queries network negative original register fallback} {
    variable $name
    if {![info exists $name]} {set $name 0}
  }
}
proc ::mls_clock371::rejected {pin} {
  variable queries;variable network;variable negative;variable original
  variable register;variable fallback
  incr queries
  if {[::get_property $pin is_register_clock]} {incr register;return 1}
  if {[llength [info commands ::sta::is_clock]]} {
    incr network
    if {![::sta::is_clock $pin]} {incr negative;return 0}
  } else {incr fallback}
  incr original
  return [expr {[llength [::get_property $pin clocks]]>0}]
}
proc ::mls_clock371::write {path} {
  variable queries;variable network;variable negative;variable original
  variable register;variable fallback
  set f [open $path {WRONLY CREAT EXCL}]
  puts $f "pin_queries\tnetwork_prechecks\tnegative_certificates\toriginal_queries\tregister_rejections\tcompatibility_fallbacks\tSTA_Path_queries\tdesign_writes\thistory_used"
  puts $f "$queries\t$network\t$negative\t$original\t$register\t$fallback\t0\t0\t0"
  close $f
}
