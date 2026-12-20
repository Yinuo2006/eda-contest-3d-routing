# Independent upper child, explicit completion barrier, bounded shared CPU budget.
namespace eval schedule24 {variable channel {}; variable joined 0}
proc schedule24::mark {event} {
  set p [file join $::env(CAL_DIAG) schedule24.tsv]
  set f [open $p a]
  puts $f "$event\t[clock microseconds]"
  close $f
}
proc schedule24::spawn {command log} {
  variable channel
  variable joined
  if {$::env(ENGINE_V24_SCHEDULE_MODE) ne {overlap} || $channel ne {}} {error "Invalid/repeated upper spawn"}
  set joined 0
  mark upper_spawn_begin
  engine_span upper_spawn {
    # Keep the child's stdin pipe open; stdout/stderr go straight to the log.
    # The explicit -exit -no_init script never reads stdin. close() later waits.
    set channel [open [concat [list |] $command [list > $log 2>@1]] w]
  }
  mark upper_spawn_end
  puts "ENGINE_V24_UPPER: asynchronous child started; log=$log"
}
proc schedule24::join {} {
  variable channel
  variable joined
  if {$channel eq {} || $joined} {error "Missing/repeated upper completion barrier"}
  mark upper_join_begin
  set joined 1
  set saved $channel
  set channel {}
  # Closing a command pipe waits for termination and propagates a nonzero child exit.
  set code [catch {close $saved} value opts]
  mark upper_join_end
  return -options $opts $value
}
proc schedule24::bottom {script} {
  mark bottom_begin
  set code [catch {uplevel 1 $script} value opts]
  mark bottom_end
  if {$code != 0 && $::env(ENGINE_V24_SCHEDULE_MODE) eq {overlap}} {
    # Reap the child on a bottom failure too; retain the original bottom error.
    catch {join}
  }
  return -options $opts $value
}
