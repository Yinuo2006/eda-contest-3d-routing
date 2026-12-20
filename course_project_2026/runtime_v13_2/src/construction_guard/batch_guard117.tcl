# Complete batch-level invariants. OpenDB object identities only; no STA Path handles.
namespace eval batch_guard117 {variable active 0; variable state {}}
proc batch_guard117::require {v msg} {if {!$v} {error "BATCH_GUARD117: $msg"}}
proc batch_guard117::net_state {n} {
  return [list [$n getName] [lsort [$n getITerms]] [lsort [$n getBTerms]]]
}
proc batch_guard117::begin {p block} {
  variable active; variable state
  require [expr {!$active}] "Reentrant batch"
  set active 1
  set began [clock microseconds]
  set targets {};set objects {}
  foreach g [dict get $p groups] {
    set name [dict get $g net];set n [$block findNet $name]
    require [expr {$n ne "NULL" && ![dict exists $targets $name] && ![dict exists $objects $n]}] "Missing or repeated original target"
    dict set targets $name [dict create object $n original [net_state $n]]
    dict set objects $n 1
  }
  set native205 $::env(ENGINE_V205_SNAPSHOT)
  require [expr {$native205 in {off on}}] "Invalid explicit snapshot mode"
  if {$native205 eq {on}} {
    set path205 [file join $::env(CAL_DIAG) snapshot205_targets.txt]
    set f205 [open $path205 {WRONLY CREAT EXCL}]
    try {dict for {name value} $targets {puts $f205 $name}} finally {close $f205}
    grt::batch_snapshot_begin205 $path205
    set placements {};set unchanged {};set hbts {}
    foreach original_hbt [dict get $p original_hbts] {
      set name [dict get $original_hbt name];set inst [$block findInst $name]
      require [expr {$inst ne {NULL} && [[$inst getMaster] getName] in {HBT_BOTIN HBT_TOPIN}}] "Missing original HBT"
      dict set hbts $name $inst
    }
    require [expr {[grt::batch_snapshot_hbts205]==[llength [dict get $p original_hbts]]}] "Initial native HBT census differs"
    set original_instance_count205 [grt::batch_snapshot_instances205]
    set original_net_count205 [grt::batch_snapshot_nets205]
    set original_non_target_count205 [grt::batch_snapshot_unchanged205]
  } else {
  set placements {};set hbts {};set unchanged {}
  foreach inst [$block getInsts] {
    dict set placements [$inst getName] [auto_mls::placement $inst]
    if {[[$inst getMaster] getName] in {HBT_BOTIN HBT_TOPIN}} {dict set hbts [$inst getName] $inst}
  }
  foreach n [$block getNets] {
    if {![dict exists $objects $n]} {dict set unchanged $n [net_state $n]}
  }
  set original_instance_count205 [dict size $placements]
  set original_net_count205 [llength [$block getNets]]
  set original_non_target_count205 [dict size $unchanged]
  }
  require [expr {[dict size $hbts]==[llength [dict get $p original_hbts]]}] "Initial HBT census differs"
  set state [dict create targets $targets placements $placements current_hbts $hbts unchanged $unchanged \
    native205 $native205 original_non_target_count205 $original_non_target_count205 initial_inst_count $original_instance_count205 initial_net_count $original_net_count205 \
    committed {} committed_nets {} added_placements {} added_count 0 begin_us [expr {[clock microseconds]-$began}]]
}
proc batch_guard117::expect_original {p n} {
  variable active; variable state
  require $active "No active batch guard"
  set name [dict get $p net]
  require [expr {[dict exists $state targets $name] && ![dict exists $state committed $name]}] "Unexpected/already committed target"
  set target [dict get $state targets $name]
  require [expr {$n eq [dict get $target object] && [net_state $n] eq [dict get $target original]}] "Original target changed before its own mutation"
}
proc batch_guard117::commit {p subnets} {
  variable active; variable state
  require $active "Commit outside active batch"
  set name [dict get $p net];set graph [dict get $p graph]
  require [expr {[dict exists $state targets $name] && ![dict exists $state committed $name]}] "Unknown/duplicate target commit"
  require [expr {[dict size $subnets]==3 && [dict get $graph added_hbts]==2}] "Not a strict single pair"
  set block [ord::get_db_block];set added_names {};set added_objects {}
  lassign [dict get $p metadata hbt_wh_dbu] width height
  foreach node [dict get $graph nodes] {
    set nm [dict get $node name];set inst [$block findInst $nm]
    set original_name205 [dict exists $state placements $nm]
    if {[dict get $state native205] eq {on}} {set original_name205 [grt::batch_snapshot_original205 $nm]}
    require [expr {$inst ne "NULL" && !$original_name205 && ![dict exists $state added_placements $nm]}] "Missing/colliding added HBT"
    lassign [dict get $node site_dbu] x y
    set master [expr {[dict get $node role] eq "source" ? "HBT_BOTIN" : "HBT_TOPIN"}]
    require [expr {[[$inst getMaster] getName] eq $master && [$inst getOrient] eq "R0"
        && [auto_mls::bounds $inst] eq [list $x $y [expr {$x+$width}] [expr {$y+$height}]]}] "Added HBT disagrees with frozen geometry/master"
    dict set state added_placements $nm [auto_mls::placement $inst]
    dict set state current_hbts $nm $inst
    dict set added_objects $inst 1;lappend added_names $nm
  }
  set collapsed {}
  dict for {nm n} $subnets {
    require [expr {[$n getName] eq $nm && ![dict exists $state committed_nets $n]}] "Subnet name/ownership collision"
    foreach term [$n getITerms] {
      if {![dict exists $added_objects [$term getInst]]} {lappend collapsed $term}
    }
    require [expr {[llength [$n getBTerms]]==0}] "Unexpected target-family port"
    dict set state committed_nets $n [net_state $n]
  }
  set before [dict get $state targets $name original]
  require [expr {[lsort $collapsed] eq [lindex $before 1] && [lindex $before 2] eq {}}] "Batch reference original terminals do not collapse exactly"
  dict set state committed $name 1
  dict incr state added_count [llength $added_names]
}
proc batch_guard117::finish {p block root} {
  variable state
  set began [clock microseconds]
  set count [dict size [dict get $state targets]]
  require [expr {[dict size [dict get $state committed]]==$count && [dict get $state added_count]==2*$count
    && [dict size [dict get $state committed_nets]]==3*$count}] "Missing/extra group commit"
  if {[dict get $state native205] eq {on}} {
    grt::batch_snapshot_verify205
  } else {
  require [expr {[llength [$block getInsts]]==[dict get $state initial_inst_count]+2*$count
    && [llength [$block getNets]]==[dict get $state initial_net_count]+2*$count}] "Final complete instance/net census differs"
  dict for {name expected} [dict get $state placements] {
    set inst [$block findInst $name]
    require [expr {$inst ne "NULL" && [auto_mls::placement $inst] eq $expected}] "Original instance/HBT placement/master changed: $name"
  }
  }
  dict for {name expected} [dict get $state added_placements] {
    set inst [$block findInst $name]
    require [expr {$inst ne "NULL" && [auto_mls::placement $inst] eq $expected}] "Added HBT changed across groups: $name"
  }
  if {[dict get $state native205] eq {off}} {
  dict for {n expected} [dict get $state unchanged] {
    require [expr {[net_state $n] eq $expected}] "Non-target original net changed"
  }
  }
  dict for {n expected} [dict get $state committed_nets] {
    require [expr {[net_state $n] eq $expected}] "Committed family changed across groups"
  }
  if {[dict get $state native205] eq {on}} {
    grt::batch_snapshot_write205 [file join $root snapshot205.tsv]
  }
  set finish_us [expr {[clock microseconds]-$began}]
  set f [open [file join $root batch_guard117.tsv] {WRONLY CREAT EXCL}]
  try {
    puts $f "key\tvalue"
    foreach {key value} [list mode batch group_count $count snapshots 1 final_checks 1 \
      original_instances [dict get $state initial_inst_count] \
      original_non_target_nets [dict get $state original_non_target_count205] \
      committed_target_subnets [dict size [dict get $state committed_nets]] \
      added_HBTs [dict get $state added_count] all_original_instances_verified 1 \
      all_non_target_nets_verified 1 all_target_families_verified 1 \
      original_target_terminals_verified 1 strict_one_pair_per_original_net 1 \
      begin_us [dict get $state begin_us] finish_us $finish_us] {puts $f "$key\t$value"}
  } finally {close $f}
  puts "ENGINE_V117_BATCH_GUARD groups=$count snapshots=1 final_checks=1 strict_pairs=1"
}
