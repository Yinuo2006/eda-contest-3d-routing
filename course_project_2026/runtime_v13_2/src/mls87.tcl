source $::env(ENGINE_TOOL_ROOT)/clock371.tcl
# Structural geometry inventory only. Never changes connectivity, placement or RC.
namespace eval mls87 {}
proc mls87::center {inst} {
  set b [$inst getBBox]
  return [list [expr {([$b xMin]+[$b xMax])/2.0}] [expr {([$b yMin]+[$b yMax])/2.0}]]
}
proc mls87::name {pin} {return "[[$pin getInst] getName]/[[$pin getMTerm] getName]"}
proc mls87::inventory {} {
  set block [ord::get_db_block];set units [$block getDbUnitsPerMicron]
  set top [::v172::top]
  set candidates {};set scanned 0;set eligible 0
  set lazy200 $::env(ENGINE_V200_LAZY)
  if {$lazy200 ni {off on}} {error "Bad lazy200 mode"}
  set expanded200 0
  set native192 $::env(ENGINE_V192_NATIVE)
  if {$native192 ni {off on}} {error "Bad native192 mode"}
  if {$lazy200 eq {on} && $native192 ne {on}} {error "Lazy200 requires native metadata"}
  if {$native192 eq {on}} {
    if {[info exists ::preflight270::candidates]} {
      set candidates $::preflight270::candidates
      set scanned $::preflight270::scanned;set eligible $::preflight270::eligible
    } else {
    set path192 $::env(CAL_DIAG)/structural192.tsv
    grt::write_structural_candidates192 $path192
    set f192 [open $path192 r]
    try {
      if {[gets $f192 line192]<0} {error "Missing structural census"}
      lassign [split $line192 "\t"] mark192 scanned eligible
      if {$mark192 ne {#}} {error "Bad structural header"}
      while {[gets $f192 line192]>=0} {
        lassign [split $line192 "\t"] nn span n
        if {$lazy200 eq {on}} {
          lappend candidates [list [expr {$span*sqrt($n-1)}] $nn {} {} {} $n]
        } else {
          incr expanded200
        set net [$block findNet $nn]
        if {$net eq {NULL}} {error "Unknown structural candidate"}
        set drivers {};set loads {}
        foreach t [$net getITerms] {
          switch -- [[$t getMTerm] getIoType] {
            OUTPUT {lappend drivers $t}
            INPUT {lappend loads $t}
            default {error "Native inventory supplied an invalid pin"}
          }
        }
        if {[llength $drivers]!=1 || [llength $loads]!=$n-1} {error "Native structural directions differ"}
        lappend candidates [list [expr {$span*sqrt($n-1)}] $nn $net [lindex $drivers 0] $loads]
        }
      }
    } finally {close $f192}
    }
    if {[llength $candidates]!=$eligible} {error "Native candidate census differs"}
  } else {
  foreach net [$block getNets] {
    incr scanned
    if {[$net getSigType] ne {SIGNAL} || [$net isSpecial] ||
        [llength [$net getBTerms]] || [$net getWire] ne {NULL} ||
        [$net getNonDefaultRule] ne {NULL}} {continue}
    set terms [$net getITerms];set n [llength $terms]
    if {$n<17 || $n>4097} {continue}
    set drivers {};set loads {};set valid 1
    set xmin 1e30;set xmax -1e30;set ymin 1e30;set ymax -1e30
    foreach t $terms {
      set inst [$t getInst];set mt [$t getMTerm]
      if {![string match *_bottom [[$inst getMaster] getName]] || [$mt getSigType] ne {SIGNAL}} {set valid 0;break}
      switch -- [$mt getIoType] {
        OUTPUT {lappend drivers $t}
        INPUT {lappend loads $t}
        default {set valid 0;break}
      }
      lassign [center $inst] x y
      set xmin [expr {min($xmin,$x)}];set xmax [expr {max($xmax,$x)}]
      set ymin [expr {min($ymin,$y)}];set ymax [expr {max($ymax,$y)}]
    }
    if {!$valid || [llength $drivers]!=1 || [llength $loads]!=$n-1} {continue}
    set span [expr {$xmax-$xmin+$ymax-$ymin}]
    if {$span<80*$units} {continue}
    incr eligible
    lappend candidates [list [expr {$span*sqrt($n-1)}] [$net getName] $net [lindex $drivers 0] $loads]
  }
  }
  # Only numeric/name values survive this call. No STA Path objects are retained.
  if {[info exists ::preflight270::selected]} {set candidates $::preflight270::selected} else {
    uplevel #0 [list source $::env(ENGINE_TOOL_ROOT)/port_feed269.tcl]
    set candidates [::port269::filter $candidates $block]
  }
  set selected [lrange [lsort -decreasing -real -index 0 [lsort -dictionary -index 1 $candidates]] 0 [expr {$top-1}]]
  set f [open $::env(CAL_DIAG)/mls87_pins.tsv {WRONLY CREAT EXCL}]
  set meta [open $::env(CAL_DIAG)/mls87_meta.tsv {WRONLY CREAT EXCL}]
  set accepted 0;set clocks 0;set missing 0
  foreach item $selected {
    lassign $item priority nn net driver loads
    if {$lazy200 eq {on}} {
      incr expanded200
      lassign $item priority nn net driver loads expected200
      set net [$block findNet $nn]
      if {$net eq {NULL}} {error "Unknown lazy candidate"}
      set drivers {};set loads {}
      foreach t [$net getITerms] {
        switch -- [[$t getMTerm] getIoType] {
          OUTPUT {lappend drivers $t}
          INPUT {lappend loads $t}
          default {error "Invalid lazy candidate pin"}
        }
      }
      if {[llength $drivers]!=1 || [llength $loads]!=$expected200-1} {error "Lazy candidate census mismatch"}
      set driver [lindex $drivers 0]
    }

    set clock 0
    foreach t [linsert $loads 0 $driver] {
      set pn [name $t]
      set p [::v172::pin $pn]
      if {[::mls_clock371::rejected $p]} {set clock 1;break}
    }
    if {$clock} {incr clocks;continue}
    incr accepted
    foreach t [linsert $loads 0 $driver] {
      set kind [expr {$t eq $driver ? "D" : "L"}]
      set inst [$t getInst];set downstream 0
      if {$kind eq {L}} {
        set depth196 $::env(ENGINE_V196_REACH)
        if {$depth196 ni {1 2}} {error "Bad structural depth196"}
        set downstream [grt::structural_load_reach196 $t $depth196]
      }
      lassign [center $inst] cx cy
      lassign [$t getAvgXY] ok px py
      if {!$ok} {error "Missing selected original terminal geometry [name $t]"}
      ::hbt82::row $f [list $nn $kind [name $t] $cx $cy $px $py $downstream]
    }
  }
  foreach {key value} [list scanned_nets $scanned geometry_eligible $eligible selected_before_clock_guard [llength $selected] accepted_nets $accepted clock_rejected $clocks net_limit $top fanout_min 16 fanout_max 4096 design_writes 0] {
    ::hbt82::row $meta [list $key $value]
  }
  close $f;close $meta
  grt::write_structural_reach196 $::env(CAL_DIAG)/reach196.tsv
  if {$::env(ENGINE_V214_CLOSURE) eq {on}} {
    ::v172::phase endpoint_closure214 {grt::write_endpoint_closure214 $::env(CAL_DIAG)/mls87_pins.tsv $::env(CAL_DIAG)/closure214.tsv}
  } elseif {$::env(ENGINE_V214_CLOSURE) ne {off}} {error "Unknown closure214 mode"}

  set f200 [open $::env(CAL_DIAG)/lazy200.tsv {WRONLY CREAT EXCL}]
  puts $f200 "mode\teligible\texpanded\tselected\n$lazy200\t$eligible\t$expanded200\t[llength $selected]"
  close $f200

  puts "ENGINE_V87_MLS_INVENTORY scanned=$scanned eligible=$eligible selected=$accepted clock_rejected=$clocks writes=0"
  return $accepted
}
