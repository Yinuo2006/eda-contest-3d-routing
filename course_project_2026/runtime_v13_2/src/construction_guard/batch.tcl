# Apply a frozen batch in one private OpenROAD process. No public input writes.
source [file join [file dirname [info script]] single_prepare.tcl]
source [file join [file dirname [info script]] batch_guard117.tcl]
namespace eval batch_mls {}
proc batch_mls::run {p} {
  auto_mls::require [expr {[dict get $p batch_schema_version]==1}] "Unsupported batch schema"
  set block [ord::get_db_block]
  set groups [dict get $p groups];set allnodes {};set allsubnets {};set allpins {};set nets {};set fanout 0
  set occupied [dict get $p original_hbts]
  auto_mls::require [expr {[dict get $p apply]==([llength $groups]>0)}] "Batch apply/groups mismatch"
  foreach g $groups {
    set net [dict get $g net]
    auto_mls::require [expr {![dict exists $nets $net]}] "Repeated batch target net"
    dict set nets $net 1;incr fanout [dict get $g fanout]
    foreach n [dict get $g graph nodes] {
      set name [dict get $n name]
      auto_mls::require [expr {![dict exists $allnodes $name]}] "Repeated batch HBT name"
      dict set allnodes $name $n
    }
    foreach s [dict get $g graph subnets] {
      set name [dict get $s name]
      auto_mls::require [expr {![dict exists $allsubnets $name]}] "Repeated batch subnet"
      dict set allsubnets $name [dict get $s die]
    }
    foreach pin [dict get $g graph loads] {
      auto_mls::require [expr {![dict exists $allpins $pin]}] "Repeated batch moved pin"
      dict set allpins $pin 1
    }
  }
  auto_mls::require [expr {$fanout==[dict get $p fanout] && [dict size $allnodes]==[dict get $p graph added_hbts]
    && [dict size $allnodes]==[llength [dict get $p graph nodes]]
    && [dict size $allpins]==[llength [dict get $p graph loads]]
    && [dict size $allsubnets]==[llength [dict get $p graph subnets]]}] "Batch aggregate counts mismatch"
  # Free allowance is a cap. Never fill it by weakening geometry or clock guards.
  set added [dict size $allnodes]
  auto_mls::require [expr {$added<=[dict get $p requested_added_hbt_budget]}] "Added HBT budget exceeded"
  set initial_count 0
  foreach inst [$block getInsts] {
    if {[[$inst getMaster] getName] in {HBT_BOTIN HBT_TOPIN}} {incr initial_count}
  }
  auto_mls::require [expr {$initial_count==[llength $occupied]}] "Initial HBT count changed"
  set root $::env(RESULTS_DIR);set ::batch_mls_sta_pins {}
  ::v172::phase batch_pinlookup {
    foreach g $groups {
      set n [$block findNet [dict get $g net]]
      dict for {pn q} [::v172::net_pin_map $n] {
        if {[dict exists $::batch_mls_sta_pins $pn]} {error "V172: repeated selected terminal $pn"}
        dict set ::batch_mls_sta_pins $pn $q
      }
    }
  }
  set ::batch_mls_defer_classifier 1
  set index 0
  ::v172::phase batch_begin {::batch_guard117::begin $p $block}
  try {
    foreach g $groups {
      dict set g role [dict get $p role];dict set g apply 1;dict set g original_hbts $occupied
      dict set g metadata [dict get $p metadata]
      set ::env(RESULTS_DIR) [file join $root batch_group_$index]
      file mkdir $::env(RESULTS_DIR)
      ::v172::phase group_construct {auto_mls::run $g}
      lassign [dict get $p metadata hbt_wh_dbu] width height
      foreach n [dict get $g graph nodes] {
        lassign [dict get $n site_dbu] x y
        set master [expr {[dict get $n role] eq "source" ? "HBT_BOTIN" : "HBT_TOPIN"}]
        lappend occupied [dict create name [dict get $n name] master $master x0 $x y0 $y x1 [expr {$x+$width}] y1 [expr {$y+$height}]]
      }
      incr index
    }
  } finally {
    set ::env(RESULTS_DIR) $root
    unset ::batch_mls_defer_classifier ::batch_mls_sta_pins
    set ::batch_guard117::active 0
  }
  ::v172::phase batch_finish {::batch_guard117::finish $p $block $root}
  set canonical [file join $root 4_1_cts.def]
  ::v172::phase canonical_def {
    if {$added==0 && [llength $groups]==0} {
      auto_mls::require [expr {[file isfile $canonical] && [file size $canonical]>0}] "Verified no-op input DEF is missing"
      set noop [open $::env(CAL_DIAG)/noop380.tsv {WRONLY CREAT EXCL}]
      puts $noop "groups\tadded_HBTs\tserialization_skipped\tfull_batch_checks_retained"
      puts $noop "0\t0\t1\t1"
      close $noop
    } else {
      write_def $canonical
    }
  }
  set ::v172_canonical_def [file normalize $canonical]
  set classifier not_applicable
  if {$added} {
    set exporter [file normalize [file join $::env(SCRIPTS_DIR) .. scripts_3D export_die_net_lists.py]]
    set def $canonical;set lists [file join $root auto_mls_preflight_lists]
    source $::env(ENGINE_TOOL_ROOT)/classifier361.tcl
    ::v172::phase die_classifier {::export_mls_classifier361 $exporter $def $lists $root}
    set bottom [auto_mls::read_names [file join $lists bottom_2d.txt]]
    set upper [auto_mls::read_names [file join $lists upper_2d.txt]]
    set special [auto_mls::read_names [file join $lists special.txt]]
    dict for {name die} $allsubnets {
      auto_mls::require [expr {![dict exists $special $name] && [dict exists $bottom $name]==($die eq "bottom")
        && [dict exists $upper $name]==($die eq "upper")}] "Batch classifier rejected: $name"
    }
    set classifier 1
  }
  set proof [dict create role [dict get $p role] apply [dict get $p apply] original_net @batch driver @batch \
    fanout $fanout original_hbt_count $initial_count added_hbts $added moved_loads [dict size $allpins] \
    placements_preserved 1 terminal_set_preserved 1 untouched_nets_preserved 1 frozen_geometry_passed 1 \
    classifier_passed $classifier group_count $index]
  auto_mls::write_manifest $proof
  puts "BATCH_MLS_PREP: groups=$index added_hbts=$added moved=[dict size $allpins] classifier_passed=$classifier"
}
if {[info exists ::env(CAL_PLAN_TCL)]} {
  source $::env(CAL_PLAN_TCL)
  batch_mls::run $::auto_mls_plan
}
