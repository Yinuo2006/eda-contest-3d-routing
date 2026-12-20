# Explicit spans, not execution tracing. Cross-process spans can overlap.
proc engine_span {label script} {
  set begin [clock microseconds]
  set code [catch {uplevel 1 $script} value options]
  set elapsed [expr {([clock microseconds] - $begin) / 1000000.0}]
  set path [file join $::env(ENGINE_PROFILE_DIRECTORY) "process_[pid].tsv"]
  set f [open $path a]
  puts $f "$label\t$elapsed\t$code"
  close $f
  return -options $options $value
}
