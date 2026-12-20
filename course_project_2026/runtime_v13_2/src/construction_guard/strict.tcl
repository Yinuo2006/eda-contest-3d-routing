# Strict gate before the frozen batch constructor can mutate the private DB.
source $::env(CAL_PLAN_TCL)
set seen {}
foreach g [dict get $::auto_mls_plan groups] {
  set net [dict get $g net];set graph [dict get $g graph]
  if {[dict exists $seen $net] || [string first __MLS__ $net]>=0} {error "STRICT76: repeated/nonoriginal net"}
  dict set seen $net 1
  if {[dict get $graph added_hbts]!=2 || [llength [dict get $graph nodes]]!=2 || [llength [dict get $graph subnets]]!=3} {
    error "STRICT76: exactly one pair per original net required"
  }
  lassign [dict get $graph nodes] up down
  if {[dict get $up role] ne "source" || [dict get $down role] ne "return"
      || [dict get $down source_id] != [dict get $up id]
      || [dict get $up upper_net] ne [dict get $down upper_net]} {error "STRICT76: broken pair"}
  dict for {pin branch} [dict get $graph branches] {
    if {[dict get $branch source_site_dbu] ne [dict get $up site_dbu]
        || [dict get $branch return_site_dbu] ne [dict get $down site_dbu]
        || [dict get $graph load_return_ids $pin] != [dict get $down id]} {error "STRICT76: branch uses another pair"}
  }
}
if {[dict get $::auto_mls_plan actual_added_hbts] != 2*[dict size $seen]
    || [llength [dict get $::auto_mls_plan original_hbts]] + 2*[dict size $seen] > [dict get $::auto_mls_plan hbt_capacity]} {
  error "STRICT76: HBT count/capacity mismatch"
}
source [file join [file dirname [info script]] batch.tcl]
