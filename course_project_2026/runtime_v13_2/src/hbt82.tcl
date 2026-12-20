# Read native HBT and connected original input terminal centroids. No design writes.
namespace eval hbt82 {}
proc hbt82::row {f fields} {
  foreach s $fields {if {[regexp {[\t\r\n]} $s]} {error "TSV control character"}}
  puts $f [join $fields "\t"]
}
proc hbt82::inventory {} {
  set ::hbt82::compatible270 1
  set shape270 {};set phase270 {}
  set block [ord::get_db_block]
  set root $::env(CAL_DIAG)
  set design [open $root/hbt82_design.tsv {WRONLY CREAT EXCL}]
  set box [$block getDieArea]
  row $design [list [$block getName] [$block getDbUnitsPerMicron] [$box xMin] [$box yMin] [$box xMax] [$box yMax]]
  close $design
  set hf [open $root/hbt82_instances.tsv {WRONLY CREAT EXCL}]
  set pf [open $root/hbt82_pins.tsv {WRONLY CREAT EXCL}]
  set hc 0;set pc 0
  foreach inst [$block getInsts] {
    set name [$inst getName]
    if {[[$inst getMaster] getName] ni {HBT_BOTIN HBT_TOPIN}} {continue}
    if {[$inst getOrient] ne {R0}} {set ::hbt82::compatible270 0}
    set box [$inst getBBox]
    set pitch270 [expr {round(6.4*[$block getDbUnitsPerMicron])}]
    set wh270 [list [expr {[$box xMax]-[$box xMin]}] [expr {[$box yMax]-[$box yMin]}]]
    set xy270 [list [expr {( ([$box xMin]%$pitch270)+$pitch270)%$pitch270}] [expr {( ([$box yMin]%$pitch270)+$pitch270)%$pitch270}]]
    if {$shape270 eq {}} {set shape270 $wh270;set phase270 $xy270}
    if {$wh270 ne $shape270 || $xy270 ne $phase270} {set ::hbt82::compatible270 0}
    row $hf [list $name [[$inst getMaster] getName] [$box xMin] [$box yMin] [$box xMax] [$box yMax] [$inst getOrient] [$inst getPlacementStatus]]
    incr hc
    set nets {}
    foreach own [$inst getITerms] {
      if {[$own getSigType] in {POWER GROUND}} {continue}
      set net [$own getNet]
      if {$net eq {NULL}} {error "Unconnected native HBT $name"}
      set nn [$net getName]
      if {[lsearch -exact $nets $nn]>=0} {error "Duplicate native HBT subnet"}
      lappend nets $nn
    }
    if {[llength $nets]!=2} {error "Expected exactly two native HBT subnets: $name"}
  }
  close $hf;close $pf
  puts "ENGINE_V82_NATIVE_INVENTORY hbts=$hc terminals=$pc writes=0"
  return $hc
}
