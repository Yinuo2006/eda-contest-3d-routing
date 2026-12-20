# V172 local helper. No OpenROAD implementation or timing-query changes.
namespace eval v172 {
  variable lookups 0
}

proc v172::top {} {
  set top 64
  if {[info exists ::env(ENGINE_V172_TOP)]} {set top $::env(ENGINE_V172_TOP)}
  if {$top ni {64 16 8}} {error "V172: ENGINE_V172_TOP must be 64, 16 or 8"}
  return $top
}

proc v172::literal_regexp {name} {
  # Character-wise escaping also preserves a literal backslash before bus brackets.
  # A list argument below prevents whitespace or Tcl metacharacters becoming argv.
  if {$name eq "" || [regexp {[\t\r\n]} $name]} {error "V172: invalid pin name"}
  set pattern {^}
  foreach ch [split $name ""] {
    scan $ch %c code
    if {$code in {92 46 94 36 124 63 42 43 40 41 91 93 123 125}} {append pattern "\\"}
    append pattern $ch
  }
  append pattern {$}
  return $pattern
}

proc v172::pin {name} {
  variable lookups
  incr lookups
  if {$name eq "" || [regexp {[\t\r\n]} $name]} {error "V172: invalid pin name"}
  # Fixed Network.i:365 calls network->findPin(path_name), not PatternMatch.
  # Tcl variable substitution is a single literal argv; no eval/glob/regexp.
  # No hierarchical scan fallback. Runtime API/name compatibility is still a gate.
  if {[info commands ::sta::find_pin] eq ""} {error "V172: missing exact sta::find_pin API"}
  set p [::sta::find_pin $name]
  if {$p in {{} NULL 0} || [llength $p]!=1} {error "V172: STA pin is missing or ambiguous: $name"}
  if {[get_full_name $p] ne $name} {error "V172: STA full_name mismatch: $name"}
  return $p
}

proc v172::net_pin_map {net} {
  if {$net eq {NULL}} {error "V172: missing selected original net"}
  set result {}
  foreach t [$net getITerms] {
    set name "[[$t getInst] getName]/[[$t getMTerm] getName]"
    if {[dict exists $result $name]} {error "V172: duplicate original terminal: $name"}
    dict set result $name [pin $name]
  }
  return $result
}

proc v172::phase {label script} {
  variable lookups
  set started [clock microseconds];set before $lookups;set status error
  try {
    set value [uplevel 1 $script]
    set status success
    return $value
  } finally {
    set elapsed [expr {[clock microseconds]-$started}]
    set queries [expr {$lookups-$before}]
    set path [file join $::env(CAL_DIAG) lean172_phases.tsv]
    set fresh [expr {![file exists $path]}]
    set f [open $path a]
    try {
      if {$fresh} {puts $f "phase\twall_us\tpin_lookups\tstatus"}
      puts $f "$label\t$elapsed\t$queries\t$status"
    } finally {close $f}
    puts "ENGINE_V172_PHASE label=$label wall_us=$elapsed pin_lookups=$queries status=$status"
  }
}
