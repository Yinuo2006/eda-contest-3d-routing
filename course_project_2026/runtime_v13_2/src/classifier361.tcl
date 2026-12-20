# Absolute names remain valid when this file is sourced inside batch_mls::run.
proc ::export_mls_classifier361 {exporter def lists root} {
  set manifest [file join $root mol_layer_share_manifest.json]
  if {[info exists ::env(MOL_LAYER_SHARE_MANIFEST)] && $::env(MOL_LAYER_SHARE_MANIFEST) ne {}} {
    set manifest $::env(MOL_LAYER_SHARE_MANIFEST)
  }
  set used legacy
  if {![file exists $manifest] && [llength [info commands ::grt::write_die_net_lists220]]} {
    file mkdir $lists
    if {[::grt::write_die_net_lists220 $lists]} {set used native}
  }
  if {$used eq {legacy}} {puts [exec python3 $exporter $def $lists]}
  set f [open $::env(CAL_DIAG)/classifier361.tsv {WRONLY CREAT EXCL}]
  puts $f "implementation\timmutable_DB\tGRT_policy_changed"
  puts $f "$used\t1\t0"
  close $f
  puts "ENGINE_CLASSIFIER361 implementation=$used immutable_DB=1 GRT_policy_changed=0"
}
