# Direct asynchronous original checker processes. No coordinator/replay process.
namespace eval check29 {variable states {}; variable started 0}
proc check29::event {event label pid {status {}}} {
  set f [open [file join $::env(CAL_DIAG) check29.tsv] a]
  fconfigure $f -encoding utf-8 -translation lf
  puts $f "$event\t$label\t[clock microseconds]\t$pid\t$status"
  close $f
}
proc check29::launch {label command} {
  variable states
  set directory [file join $::env(CAL_DIAG) checknative29]
  set out [file join $directory ${label}.stdout]
  set err [file join $directory ${label}.stderr]
  foreach path [list $out $err [file join $directory ${label}.argv]] {
    if {[file exists $path]} {error "V29 requires fresh checker files: $path"}
  }
  set f [open [file join $directory ${label}.argv] {WRONLY CREAT EXCL}]
  fconfigure $f -encoding utf-8 -translation lf
  foreach arg $command {puts $f $arg}
  close $f
  set f [open [file join $directory ${label}.limits] {WRONLY CREAT EXCL}]
  foreach key {OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS NUMEXPR_NUM_THREADS} {
    puts $f "$key=$::env($key)"
  }
  close $f
  # Redirection to files avoids pipe-capacity deadlock, including large reports.
  # Open a writable pipe and close it at the barrier to reap/obtain exit status.
  set pipe [open [concat [list |] $command [list > $out 2> $err]] w]
  set pid [pid $pipe]
  dict set states $label [dict create channel $pipe command $command pid $pid out $out err $err]
  event launch $label $pid
}
proc check29::reap {label} {
  variable states
  set state [dict get $states $label]
  if {[dict exists $state code]} {error "Repeated checker barrier: $label"}
  event wait_begin $label [dict get $state pid]
  set code [catch {close [dict get $state channel]} message options]
  dict set state code $code
  dict set state message $message
  dict set state options $options
  dict set states $label $state
  event wait_end $label [dict get $state pid] $code
  # Store the raw Tcl close options, preserving CHILDSTATUS/CHILDKILLED.
  set f [open [file join $::env(CAL_DIAG) checknative29 ${label}.close] {WRONLY CREAT EXCL}]
  fconfigure $f -encoding utf-8 -translation lf
  puts $f [list $code $message $options]
  close $f
}
proc check29::read_text {path} {
  set f [open $path r]
  # Tcl exec decodes child output with the interpreter's system encoding.
  # It is UTF-8 in the Linux evaluator; preserve native behavior on Windows too.
  fconfigure $f -encoding [encoding system] -translation auto
  set value [read $f]
  close $f
  return $value
}
proc check29::start {layer diagnosis} {
  variable started
  variable states
  if {$started} {error "Repeated native checker schedule"}
  set started 1
  set directory [file join $::env(CAL_DIAG) checknative29]
  if {[file exists $directory]} {error "V29 refuses an existing checker directory"}
  file mkdir $directory
  # Both checkers are pure Python. Match v28's four single-thread limits.
  set saved {}
  foreach key {OMP_NUM_THREADS OPENBLAS_NUM_THREADS MKL_NUM_THREADS NUMEXPR_NUM_THREADS} {
    if {[info exists ::env($key)]} {dict set saved $key [list 1 $::env($key)]} else {dict set saved $key [list 0 {}]}
    set ::env($key) 1
  }
  event begin schedule {}
  set code [catch {
    launch layer $layer
    launch diagnosis $diagnosis
  } result opts]
  foreach key [dict keys $saved] {
    lassign [dict get $saved $key] exists value
    if {$exists} {set ::env($key) $value} else {unset ::env($key)}
  }
  # Every launched child is reaped, including a layer failure or launch failure.
  foreach label {layer diagnosis} {
    if {[dict exists $states $label]} {reap $label}
  }
  event end schedule {}
  if {$code} {return -options $opts $result}
}
proc check29::result {label command} {
  variable states
  if {$label ni {layer diagnosis}} {error "Unknown native checker label: $label"}
  set state [dict get $states $label]
  if {[dict get $state command] ne $command} {error "Actual native checker argv differs"}
  if {[dict exists $state consumed]} {error "Repeated checker result consumption: $label"}
  dict set states $label consumed 1
  set out [read_text [dict get $state out]]
  set err [read_text [dict get $state err]]
  set code [dict get $state code]
  set options [dict get $state options]
  set result "$out$err"
  # Tcl exec appends the abnormal-exit message only when stderr is empty.
  if {$code && $err eq {}} {append result [dict get $state message]}
  # Tcl exec removes exactly one trailing newline, not arbitrary whitespace.
  if {[string index $result end] eq "\n"} {set result [string range $result 0 end-1]}
  if {!$code && $err ne {}} {
    set code 1
    set options [dict create -code 1 -level 0 -errorcode NONE]
  }
  if {$code} {dict set options -errorinfo $result}
  event consume $label [dict get $state pid] $code
  return -options $options $result
}
