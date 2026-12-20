# Loaded OpenDB is authoritative. Retain Python for manifest/unsupported inputs.
proc export_die_lists220 {export_py def_file list_dir} {
  set mode $::env(ENGINE_V220_PARTITION)
  if {$mode ni {off native}} {error {Invalid native partition mode220}}
  set start [clock microseconds]
  set used legacy
  if {$mode eq {native}} {
    set manifest [file join $::env(RESULTS_DIR) mol_layer_share_manifest.json]
    if {[info exists ::env(MOL_LAYER_SHARE_MANIFEST)] && $::env(MOL_LAYER_SHARE_MANIFEST) ne {}} {
      set manifest $::env(MOL_LAYER_SHARE_MANIFEST)
    }
    if {![file exists $manifest]} {
      file mkdir $list_dir
      if {[grt::write_die_net_lists220 $list_dir]} {set used native}
    }
  }
  if {$used eq {legacy}} {exec python3 $export_py $def_file $list_dir}
  set elapsed [expr {[clock microseconds]-$start}]
  set f [open $::env(CAL_DIAG)/partition220.tsv {WRONLY CREAT EXCL}]
  puts $f "requested\tactual\telapsed_us\timmutable_DB\tGRT_policy_changed"
  puts $f "$mode\t$used\t$elapsed\t1\t0"
  close $f
  puts "ENGINE_PARTITION220 requested=$mode actual=$used elapsed_us=$elapsed"
}
