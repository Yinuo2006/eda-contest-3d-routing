set base /workspace/Open3DBench/.contest/evaluator-work/bp_fe_20261004_045150_28242/results/nangate45_3D/bp_fe/contest_eval_bp_fe_20261004_045150_28242
set plat /workspace/Open3DBench/input/open3dbench_8cases_post_hbt_input_20260724/platforms/nangate45_3D
foreach lib [glob $plat/lib*/*.lib] { read_liberty $lib }
read_db $base/5_2_route.odb
read_sdc /workspace/Open3DBench/.contest/flow-work/results/nangate45_3D/bp_fe/baseline/4_cts.sdc
read_spef $base/6_final.spef

puts "=== nets driven by input1194 (reset buffer) ==="
foreach pin [get_pins input1194/*] {
  set n [get_nets -of_objects $pin]
  if {$n eq ""} continue
  set nn [get_full_name $n]
  set fan [llength [get_pins -of_objects $n]]
  puts "pin [get_full_name $pin] -> net $nn : $fan pins"
  if {[get_property $pin direction] eq "output"} {
    report_net $nn
  }
}
puts "=== nets driven by input1194 (reset buffer) ==="
foreach pin [get_pins input1194/*] {
  set n [get_nets -of_objects $pin]
  if {$n eq ""} continue
  set nn [get_full_name $n]
  set fan [llength [get_pins -of_objects $n]]
  puts "pin [get_full_name $pin] -> net $nn : $fan pins"
  if {[get_property $pin direction] eq "output"} {
    report_net $nn
  }
}

puts ""
puts "=== worst 2000 violating paths, grouped by startpoint ==="
array set cnt {}
array set sum {}
set tot 0.0
set paths [find_timing_paths -path_delay max -group_path_count 2000 -slack_max 0 -unique_paths_to_endpoint]
puts "paths collected: [llength $paths]"
foreach p $paths {
  set sp [get_full_name [get_property $p startpoint]]
  set s  [get_property $p slack]
  set tot [expr {$tot + $s}]
  if {[info exists cnt($sp)]} { incr cnt($sp); set sum($sp) [expr {$sum($sp)+$s}] } else { set cnt($sp) 1; set sum($sp) $s }
}
puts "sum of slack over these paths: [format %.1f $tot] ns"
set lst {}
foreach k [array names cnt] { lappend lst [list $k $cnt($k) $sum($k)] }
foreach e [lrange [lsort -integer -decreasing -index 1 $lst] 0 14] {
  puts [format "  %5d paths  %10.1f ns  %s" [lindex $e 1] [lindex $e 2] [lindex $e 0]]
}
report_tns
report_wns
exit
