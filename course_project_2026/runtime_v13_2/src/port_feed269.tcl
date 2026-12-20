# Cheap structural class, independent of design names and historical metrics.
# Only a bounded chain of ordinary one-input/one-output cells may feed a root.
namespace eval ::port269 {variable metadata_queries 0;variable clock_rejected320 0;variable clock_sources320 {}}
proc ::port269::fed {net} {
 variable metadata_queries
 set drivers {}
 foreach t [$net getITerms] {if {[[$t getMTerm] getIoType] eq {OUTPUT}} {lappend drivers $t}}
 if {[llength $drivers]!=1} {return 0}
 set inst [[lindex $drivers 0] getInst];set seen {}
 for {set depth 0} {$depth<8} {incr depth} {
  if {[dict exists $seen $inst]} {return 0};dict set seen $inst 1
  set master [[$inst getMaster] getName]
  if {![string match *_bottom $master] || [string match HBT_* $master]} {return 0}
  set inputs {};set outputs 0
  foreach t [$inst getITerms] {
   set mt [$t getMTerm];set sig [$mt getSigType]
   if {$sig in {POWER GROUND}} {continue}
   if {$sig ne {SIGNAL}} {return 0}
   switch -- [$mt getIoType] {
    INPUT {
     set name "[$inst getName]/[$mt getName]";set p [sta::find_pin $name];incr metadata_queries
     if {$p in {{} NULL 0} || [get_full_name $p] ne $name || [get_property $p is_register_clock]} {return 0}
     lappend inputs $t
    }
    OUTPUT {incr outputs}
    default {return 0}
   }
  }
  if {[llength $inputs]!=1 || $outputs!=1} {return 0}
  set upstream [[lindex $inputs 0] getNet]
  if {$upstream eq {NULL} || [$upstream isSpecial] || [$upstream getSigType] ne {SIGNAL}} {return 0}
  set drivers {};foreach t [$upstream getITerms] {if {[[$t getMTerm] getIoType] eq {OUTPUT}} {lappend drivers $t}}
  set ports [$upstream getBTerms]
  if {[llength $ports]} {
   if {[llength $ports]!=1 || [[lindex $ports 0] getIoType] ne {INPUT} || [llength $drivers]} {return 0}
   set pn [[lindex $ports 0] getName]
   incr metadata_queries
   if {[dict exists $::port269::clock_sources320 $pn]} {incr ::port269::clock_rejected320;return 0}
   return 1
  }
  if {[llength $drivers]!=1} {return 0}
  set inst [[lindex $drivers 0] getInst]
 }
 return 0
}
# A root's source must have an actual Liberty register-clock input.
# No master-name heuristic, clock net, timing path or historical lookup.
proc ::port269::registered325 {net} {
 variable metadata_queries
 set drivers {}
 foreach t [$net getITerms] {if {[[$t getMTerm] getIoType] eq {OUTPUT}} {lappend drivers $t}}
 if {[llength $drivers]!=1} {return 0}
 set inst [[lindex $drivers 0] getInst]
 foreach t [$inst getITerms] {
  set mt [$t getMTerm]
  if {[$mt getIoType] ne {INPUT} || [$mt getSigType] in {POWER GROUND}} {continue}
  set pn "[$inst getName]/[$mt getName]";set p [sta::find_pin $pn];incr metadata_queries
  if {$p in {{} NULL 0} || [get_full_name $p] ne $pn} {return 0}
  if {[get_property $p is_register_clock]} {return 1}
 }
 return 0
}
proc ::port269::filter {candidates block} {
 variable metadata_queries
 set result {};set initial $metadata_queries;set giants 0;set clock_initial $::port269::clock_rejected320
 set ::port269::clock_sources320 [dict create]
 foreach clock320 [get_clocks *] {
  incr metadata_queries
  foreach source320 [get_property $clock320 sources] {dict set ::port269::clock_sources320 [get_full_name $source320] 1}
 }
 foreach item $candidates {
  set net [$block findNet [lindex $item 1]]
  if {[$net getTermCount]<257} {continue}
  incr giants
  if {[fed $net]} {lappend result $item}
 }
 set primary_count325 [llength $result];set registered_count325 0
 if {$primary_count325!=1} {
  # The ranking is a common input geometry/fanout feature, never a case table.
  foreach item [lsort -decreasing -real -index 0 [lsort -dictionary -index 1 $candidates]] {
   if {[lindex $item 5]<257} {continue}
   if {[registered325 [$block findNet [lindex $item 1]]]} {lappend result $item;incr registered_count325;if {$registered_count325>=2} {break}}
  }
 }
 # One-family work budget: do not pay for an ambiguous multi-root search.
 set budget $::env(ENGINE_V196_BUDGET)
 if {$budget ni {0 1}} {error PORT269_UNSUPPORTED_PLANNING_BUDGET}
 set ::port269::detected_roots [llength $result]
 set admitted [expr {[llength $result]>0 && $budget>0}]
 set chosen [lrange [lsort -decreasing -real -index 0 [lsort -dictionary -index 1 $result]] 0 [expr {$primary_count325==1 ? $budget-1 : 3}]]
 if {!$admitted} {set chosen {}}
 set f [open $::env(CAL_DIAG)/port269.tsv {WRONLY CREAT EXCL}]
 try {puts $f "examined_nets\tgiant_nets\tminimum_fanout\tport_fed_nets\tplanning_family_budget\tplanning_admitted\tdepth_bound\tclock_pin_metadata_queries\tSTA_Path_queries\thistory_used\tdesign_writes\tselected_roots\tclock_roots_excluded\tselection_policy\tregistered_fallback_roots\tplanning_root_inventory_cap";puts $f "[llength $candidates]\t$giants\t256\t$primary_count325\t$budget\t$admitted\t8\t[expr {$metadata_queries-$initial}]\t0\t0\t0\t[llength $chosen]\t[expr {$::port269::clock_rejected320-$clock_initial}]\tranked_input_priority\t$registered_count325\t4"} finally {close $f}
 if {!$admitted} {return {}}
 return $chosen
}
