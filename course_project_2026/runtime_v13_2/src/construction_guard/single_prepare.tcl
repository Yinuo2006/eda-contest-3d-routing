if {![llength [info commands ::mls_clock371::rejected]]} {source $::env(ENGINE_TOOL_ROOT)/clock371.tcl}
# Frozen graph preparation. Only passive HBT instances and signal subnets are added.
namespace eval auto_mls {}
proc auto_mls::require {v msg} {if {!$v} {error "AUTO_MLS: $msg"}}
proc auto_mls::bounds {inst} {
  set b [$inst getBBox]; return [list [$b xMin] [$b yMin] [$b xMax] [$b yMax]]
}
proc auto_mls::center {inst} {
  lassign [bounds $inst] x y xx yy; return [list [expr {($x+$xx)/2.0}] [expr {($y+$yy)/2.0}]]
}
proc auto_mls::placement {inst} {
  return [list [[$inst getMaster] getName] [$inst getOrient] [$inst getPlacementStatus] [bounds $inst]]
}
proc auto_mls::pin_name {t} {return "[[$t getInst] getName]/[[$t getMTerm] getName]"}
proc auto_mls::l1 {a b} {return [expr {abs([lindex $a 0]-[lindex $b 0])+abs([lindex $a 1]-[lindex $b 1])}]}
proc auto_mls::same_point {a b} {return [expr {[l1 $a $b]<1e-6}]}
proc auto_mls::spaced {a b pitch} {return [expr {abs([lindex $a 0]-[lindex $b 0]) >= $pitch || abs([lindex $a 1]-[lindex $b 1]) >= $pitch}]}
proc auto_mls::read_names {path} {
  set f [open $path r];set d {}
  try {foreach line [split [read $f] "\n"] {set line [string trim $line];if {$line ne ""} {dict set d $line 1}}} finally {close $f}
  return $d
}
proc auto_mls::write_manifest {d} {
  set f [open [file join $::env(RESULTS_DIR) auto_mls_proof.tsv] {WRONLY CREAT EXCL}]
  try {puts $f "key\tvalue";dict for {k v} $d {puts $f "$k\t$v"}} finally {close $f}
}
proc auto_mls::check_master {m bd td} {
  require [expr {$m ne "NULL"}] "Missing HBT master"
  foreach pin {BOT TOP} direction [list $bd $td] {
    set t [$m findMTerm $pin]
    require [expr {$t ne "NULL" && [$t getIoType] eq $direction && [$t getSigType] eq "SIGNAL"}] "HBT direction/type mismatch"
  }
}
proc auto_mls::run {p} {
  set block [ord::get_db_block];set db [ord::get_db]
  set original [dict get $p net];set net [$block findNet $original]
  require [expr {$net ne "NULL" && [$net getSigType] eq "SIGNAL" && ![$net isSpecial]}] "Missing ordinary input net"
  require [expr {[llength [$net getBTerms]]==0 && [$net getWire] eq "NULL" && [$net getNonDefaultRule] eq "NULL"}] "Target must be an unrouted internal net without NDR"
  set meta [dict get $p metadata];set graph [dict get $p graph]
  set access_pitches [dict get $meta access_offset_pitches]
  set source_access_pitches [expr {[dict exists $meta source_access_offset_pitches] ? [dict get $meta source_access_offset_pitches] : $access_pitches}]
  require [expr {$source_access_pitches in {2 4} && $source_access_pitches<=$access_pitches}] "Invalid source access guard"
  require [expr {$access_pitches in {2 4 8 16 32 64}}] "Unsupported explicit access guard"
  set units [$block getDbUnitsPerMicron];set pitch [dict get $meta pitch_dbu]
  require [expr {$units==[dict get $meta units] && $pitch==int(round(6.4*$units))}] "Unsupported pitch/DBU model"
  set die [$block getDieArea];set area [list [$die xMin] [$die yMin] [$die xMax] [$die yMax]]
  require [expr {$area eq [dict get $meta diearea_dbu]}] "Input DIEAREA changed"
  set bot [$db findMaster HBT_BOTIN];set top [$db findMaster HBT_TOPIN]
  check_master $bot INPUT OUTPUT;check_master $top OUTPUT INPUT
  set width [$bot getWidth];set height [$bot getHeight]
  require [expr {$width==[$top getWidth] && $height==[$top getHeight] && [list $width $height] eq [dict get $meta hbt_wh_dbu]}] "Input HBT dimensions changed"
  set pins {};set sinks {};set drivers {}
  if {[info exists ::batch_mls_sta_pins]} {
    set sta_pins $::batch_mls_sta_pins
  } else {
    set sta_pins [::v172::net_pin_map $net]
  }
  foreach t [$net getITerms] {
    set name [pin_name $t];set m [$t getMTerm];set inst [$t getInst]
    require [expr {[string match *_bottom [[$inst getMaster] getName]] && [$m getSigType] eq "SIGNAL" && ![dict exists $pins $name]}] "Non-bottom, duplicate or nonsignal terminal"
    require [dict exists $sta_pins $name] "Missing STA input pin mapping: $name"
    set q [dict get $sta_pins $name]
    require [expr {![::mls_clock371::rejected $q]}] "Clock terminal is not eligible for MLS"
    dict set pins $name $t
    switch -- [$m getIoType] {
      OUTPUT {lappend drivers $name}
      INPUT {dict set sinks $name $t}
      default {error "AUTO_MLS: ambiguous terminal direction"}
    }
  }
  require [expr {$drivers eq [list [dict get $p driver]] && [dict size $sinks]==[dict get $p fanout]}] "Fresh input driver/fanout changed"
  set expected [dict get $p load_centers_dbu]
  require [expr {[lsort [dict keys $sinks]] eq [lsort [dict keys $expected]]}] "Original terminal set changed"
  dict for {name t} $sinks {require [same_point [center [$t getInst]] [dict get $expected $name]] "Load geometry changed: $name"}
  set driver [dict get $pins [dict get $p driver]];set dc [center [$driver getInst]]
  require [same_point $dc [dict get $p driver_center_dbu]] "Driver geometry changed"
  ::batch_guard117::expect_original $p $net
  set old_hbts [dict get $::batch_guard117::state current_hbts]
  set previous_added [dict get $::batch_guard117::state added_count]
  set previous_groups [dict size [dict get $::batch_guard117::state committed]]
  set expected_inst_count [expr {[dict get $::batch_guard117::state initial_inst_count]+$previous_added}]
  set expected_net_count [expr {[dict get $::batch_guard117::state initial_net_count]+2*$previous_groups}]
  require [expr {[dict size $old_hbts]==[llength [dict get $p original_hbts]]}] "Original HBT count changed"
  set occupied {};set phase {}
  foreach h [dict get $p original_hbts] {
    set name [dict get $h name];require [dict exists $old_hbts $name] "Missing original HBT: $name"
    set inst [dict get $old_hbts $name];set b [bounds $inst]
    require [expr {$b eq [list [dict get $h x0] [dict get $h y0] [dict get $h x1] [dict get $h y1]] && [[$inst getMaster] getName] eq [dict get $h master]}] "Original HBT position/master changed"
    lappend occupied [center $inst]
    lassign $b x y xx yy
    set residue [list [expr {(($x%$pitch)+$pitch)%$pitch}] [expr {(($y%$pitch)+$pitch)%$pitch}]]
    if {$phase eq ""} {set phase $residue} else {require [expr {$phase eq $residue}] "Inconsistent original HBT grid"}
  }
  set nodes [dict get $graph nodes];set centers {};set node_ids {};set added_names {}
  foreach node $nodes {
    set id [dict get $node id];set name [dict get $node name];set site [dict get $node site_dbu];lassign $site x y
    require [expr {![dict exists $node_ids $id] && [$block findInst $name] eq "NULL"}] "HBT ID/name collision"
    dict set node_ids $id $node;lappend added_names $name
    require [expr {[string is integer -strict $x] && [string is integer -strict $y] && [list [expr {(($x%$pitch)+$pitch)%$pitch}] [expr {(($y%$pitch)+$pitch)%$pitch}]] eq $phase && $x>=[$die xMin] && $y>=[$die yMin] && $x+$width<=[$die xMax] && $y+$height<=[$die yMax]}] "New HBT is outside die/grid"
    set c [list [expr {$x+$width/2.0}] [expr {$y+$height/2.0}]]
    foreach other $occupied {require [spaced $c $other $pitch] "New HBT spacing conflicts"}
    lappend occupied $c;dict set centers $id $c
  }
  require [expr {[llength $nodes]==[dict get $graph added_hbts]}] "HBT graph count mismatch"
  dict for {load ret} [dict get $graph load_return_ids] {
    require [expr {[dict exists $sinks $load] && [dict exists $node_ids $ret]}] "Graph references missing load/return"
    set rn [dict get $node_ids $ret];require [expr {[dict get $rn role] eq "return"}] "Load attached to non-return HBT"
    set sid [dict get $rn source_id];set sn [dict get $node_ids $sid]
    require [expr {[dict get $sn role] eq "source" && [dict get $sn upper_net] eq [dict get $rn upper_net]}] "Broken source/return ownership"
    set br [dict get $graph branches $load]
    require [expr {[dict get $br source_site_dbu] eq [dict get $sn site_dbu] && [dict get $br return_site_dbu] eq [dict get $rn site_dbu]}] "Graph deviates from frozen branch"
    set sink [dict get $expected $load];set a [dict get $centers $sid];set b [dict get $centers $ret]
    set direct [l1 $dc $sink];set so [l1 $dc $a];set ro [l1 $b $sink];set forced [expr {$so+[l1 $a $b]+$ro}]
    require [expr {$direct>=80*$units && $so<=$source_access_pitches*$pitch+1e-7 && $ro<=$access_pitches*$pitch+1e-7 && $forced-$direct<=2*$pitch+1e-7 && $forced<=1.05*$direct+1e-7}] "Frozen branch fails geometry guards: $load"
  }
  set exporter [file normalize [file join $::env(SCRIPTS_DIR) .. scripts_3D export_die_net_lists.py]]
  require [file isfile $exporter] "Missing official die classifier"
  foreach s [dict get $graph subnets] {require [expr {[$block findNet [dict get $s name]] eq "NULL"}] "Subnet name collision"}
  set proof [dict create role [dict get $p role] apply [dict get $p apply] original_net $original driver [dict get $p driver] fanout [dict size $sinks] original_hbt_count [dict size $old_hbts] placements_preserved 1 terminal_set_preserved 1 untouched_nets_preserved 1 frozen_geometry_passed 1]
  if {![dict get $p apply]} {
    dict set proof added_hbts 0;dict set proof moved_loads 0;dict set proof classifier_passed not_applicable
    write_manifest $proof
    puts "AUTO_MLS_PREP: role=[dict get $p role] apply=0 added_hbts=0 input_verified=1"
    return
  }
  # All preflight guards above run BEFORE any design mutation.
  set original_terms [$net getITerms];set made {};set subnets {}
  require [$net rename [dict get $graph source_subnet]] "Source net rename failed"
  dict set subnets [dict get $graph source_subnet] $net
  foreach s [lrange [dict get $graph subnets] 1 end] {
    set n [odb::dbNet_create $block [dict get $s name]];require [expr {$n ne "NULL"}] "Subnet creation failed"
    $n setSigType SIGNAL;dict set subnets [dict get $s name] $n
  }
  set reference [lindex [dict values $old_hbts] 0]
  foreach node $nodes {
    set master [expr {[dict get $node role] eq "source" ? $bot : $top}]
    set h [odb::dbInst_create $block $master [dict get $node name]];require [expr {$h ne "NULL"}] "HBT creation failed"
    $h setOrient R0;$h setLocation {*}[dict get $node site_dbu];$h setPlacementStatus [$reference getPlacementStatus]
    dict set made [dict get $node id] $h
    if {[dict get $node role] eq "source"} {[$h findITerm BOT] connect $net} else {[$h findITerm BOT] connect [dict get $subnets [dict get $node bottom_net]]}
    [$h findITerm TOP] connect [dict get $subnets [dict get $node upper_net]]
  }
  dict for {name ret} [dict get $graph load_return_ids] {
    set t [dict get $sinks $name];$t disconnect
    $t connect [dict get $subnets [dict get $node_ids $ret bottom_net]]
  }
  set collapsed {}
  dict for {name n} $subnets {foreach t [$n getITerms] {if {[lsearch -exact $added_names [[$t getInst] getName]]<0} {lappend collapsed $t}}}
  require [expr {[lsort $collapsed] eq [lsort $original_terms]}] "Collapsed original terminal set changed"
  dict for {name t} $sinks {
    set want $net
    if {[dict exists $graph load_return_ids $name]} {set ret [dict get $graph load_return_ids $name];set want [dict get $subnets [dict get $node_ids $ret bottom_net]]}
    require [expr {[$t getNet] eq $want}] "Incorrect original load partition: $name"
  }
  require [expr {[$driver getNet] eq $net && [llength [$block getInsts]]==$expected_inst_count+[llength $nodes] && [llength [$block getNets]]==$expected_net_count-1+[dict size $subnets]}] "Unexpected instance/net count or driver movement"
  # Complete original-instance and non-target-net checks occur once after the batch.
  # Every target family is additionally committed and compared again at batch end.
  # Certify cardinality and one signal driver per subnet after passive splitting.
  set sources 0
  foreach node $nodes {if {[dict get $node role] eq "source"} {incr sources}}
  require [expr {[llength [$net getITerms]]==[dict size $sinks]+1-[dict size [dict get $graph load_return_ids]]+$sources}] "Source subnet cardinality changed"
  foreach node $nodes {
    if {[dict get $node role] eq "source"} {
      set count 1
      foreach ret $nodes {if {[dict get $ret role] eq "return" && [dict get $ret source_id]==[dict get $node id]} {incr count}}
      set n [dict get $subnets [dict get $node upper_net]]
    } else {
      set count 1
      dict for {load id} [dict get $graph load_return_ids] {if {$id==[dict get $node id]} {incr count}}
      set n [dict get $subnets [dict get $node bottom_net]]
    }
    require [expr {[llength [$n getITerms]]==$count}] "Branch subnet cardinality changed"
  }
  dict for {name n} $subnets {
    set outputs 0
    foreach t [$n getITerms] {if {[[$t getMTerm] getIoType] eq "OUTPUT"} {incr outputs}}
    require [expr {$outputs==1 && [llength [$n getBTerms]]==0}] "Unexpected subnet driver or port count"
  }
  if {![info exists ::batch_mls_defer_classifier] || !$::batch_mls_defer_classifier} {
  set def [file join $::env(RESULTS_DIR) auto_mls_preflight.def];set lists [file join $::env(RESULTS_DIR) auto_mls_preflight_lists]
  write_def $def;puts [exec python3 $exporter $def $lists]
  set bn [read_names [file join $lists bottom_2d.txt]];set un [read_names [file join $lists upper_2d.txt]];set sp [read_names [file join $lists special.txt]]
  foreach s [dict get $graph subnets] {
    set name [dict get $s name];set inbot [dict exists $bn $name];set intop [dict exists $un $name]
    require [expr {![dict exists $sp $name] && $inbot==([dict get $s die] eq "bottom") && $intop==([dict get $s die] eq "upper")}] "Die classifier rejected subnet: $name"
  }
    dict set proof classifier_passed 1
  } else {
    dict set proof classifier_passed deferred_to_batch
  }
  dict set proof added_hbts [llength $nodes];dict set proof moved_loads [dict size [dict get $graph load_return_ids]]
  dict set proof added_names $added_names
  dict set proof subnets [dict keys $subnets]
  ::batch_guard117::commit $p $subnets
  write_manifest $proof
  puts "AUTO_MLS_PREP: role=[dict get $p role] apply=1 moved=[dict size [dict get $graph load_return_ids]] added_hbts=[llength $nodes] classifier_passed=[dict get $proof classifier_passed]"
}
