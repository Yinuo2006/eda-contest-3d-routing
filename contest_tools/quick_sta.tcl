# usage: EVAL_DIR=<evaluator result dir> openroad -exit quick_sta.tcl
set D $::env(EVAL_DIR)
set plat /workspace/Open3DBench/input/open3dbench_8cases_post_hbt_input_20260724/platforms/nangate45_3D
foreach lib [glob $plat/lib*/*.lib] { read_liberty $lib }
read_db $D/6_final.odb
read_sdc $D/6_1_fill.sdc
source $plat/setRC.tcl
set_propagated_clock [all_clocks]

# Mirror evaluator's contest_read_flat_spef: rewrite *DIVIDER to | then read
set spef_tmp /tmp/quick_sta_[pid].spef
set in  [open $D/6_final.spef r]
set out [open $spef_tmp w]
while {[gets $in line] >= 0} {
  if {[regexp {^\*DIVIDER\s+\S+\s*$} $line]} { puts $out "*DIVIDER |" } else { puts $out $line }
}
close $in; close $out
set_hierarchy_separator "|"
read_spef $spef_tmp
file delete $spef_tmp
puts "=== headline ==="
report_tns
report_wns

puts "=== top high-fanout nets ==="
set lst {}
foreach n [get_nets -hierarchical *] {
  set k [llength [get_pins -of_objects $n]]
  if {$k >= 100} { lappend lst [list [get_full_name $n] $k] }
}
foreach e [lrange [lsort -integer -decreasing -index 1 $lst] 0 19] {
  puts [format "  %5d pins  %s" [lindex $e 1] [lindex $e 0]]
}

puts "=== worst 3000 violating paths grouped by startpoint ==="
array set cnt {}
array set sum {}
set paths [find_timing_paths -path_delay max -group_path_count 3000 -slack_max 0]
foreach p $paths {
  set sp [get_full_name [get_property $p startpoint]]
  set s  [get_property $p slack]
  if {[info exists cnt($sp)]} { incr cnt($sp); set sum($sp) [expr {$sum($sp)+$s}] } else { set cnt($sp) 1; set sum($sp) $s }
}
set lst {}
foreach k [array names cnt] { lappend lst [list $k $cnt($k) $sum($k)] }
foreach e [lrange [lsort -real -index 2 $lst] 0 14] {
  puts [format "  %5d paths  %10.1f ns  %s" [lindex $e 1] [lindex $e 2] [lindex $e 0]]
}
exit
