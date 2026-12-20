# Read-only physical and connectivity identity snapshots. No SDC/STA handles.
proc row {f values} {
  foreach v $values {if {[regexp {[\t\r\n]} $v]} {error "TSV control character"}}
  puts $f [join $values "\t"]
}
proc snap {odb folder} {
  read_db $odb
  set b [ord::get_db_block]
  file mkdir $folder
  set f [open $folder/design.tsv {WRONLY CREAT EXCL}]
  set box [$b getDieArea]
  row $f [list [$b getName] [$b getDbUnitsPerMicron] [$box xMin] [$box yMin] [$box xMax] [$box yMax]]
  close $f
  set f [open $folder/instances.tsv {WRONLY CREAT EXCL}]
  foreach i [$b getInsts] {
    set box [$i getBBox]
    row $f [list [$i getName] [[$i getMaster] getName] [$box xMin] [$box yMin] [$box xMax] [$box yMax] [$i getOrient] [$i getPlacementStatus]]
  }
  close $f
  set f [open $folder/nets.tsv {WRONLY CREAT EXCL}]
  set t [open $folder/terminals.tsv {WRONLY CREAT EXCL}]
  set g [open $folder/guides.tsv {WRONLY CREAT EXCL}]
  foreach n [$b getNets] {
    set name [$n getName]
    row $f [list $name [$n getSigType] [$n isSpecial]]
    foreach it [$n getITerms] {row $t [list $name I [[$it getInst] getName] [[$it getMTerm] getName]]}
    foreach bt [$n getBTerms] {row $t [list $name B {} [$bt getName]]}
    foreach guide [$n getGuides] {
      set box [$guide getBox]
      row $g [list $name [[$guide getLayer] getName] [$box xMin] [$box yMin] [$box xMax] [$box yMax]]
    }
  }
  close $f;close $t;close $g
  set f [open $folder/ports.tsv {WRONLY CREAT EXCL}]
  foreach bt [$b getBTerms] {
    foreach bp [$bt getBPins] {
      foreach box [$bp getBoxes] {
        row $f [list [$bt getName] [$bt getIoType] [$bt getSigType] [$bp getPlacementStatus] [[$box getTechLayer] getName] [$box xMin] [$box yMin] [$box xMax] [$box yMax]]
      }
    }
  }
  close $f
}
if {[catch {
  snap $::env(ENGINE_AUDIT_ODB) $::env(ENGINE_AUDIT_OUT)
} msg opts]} {
  puts stderr "ENGINE_AUDIT_ERROR: $msg"
  puts stderr [dict get $opts -errorinfo]
  exit 1
}
exit 0
