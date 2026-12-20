namespace eval nativecone261 {}
proc nativecone261::before {} {
 if {[file exists $::env(CAL_DIAG)/mls270_active.txt]} {
   set ::env(ENGINE_SMALL_TREE257) off
   if {[grt::tree_policy257] ne {off}} {error MLS270_UNEXPECTED_PREEXISTING_TREE_CACHE}
 }
 set mode $::env(ENGINE_CONE261)
 if {$mode ni {off cap64 protect safe adaptive}} {error UNKNOWN_NATIVE_CONE_POLICY}
 if {$mode in {off cap64}} {return}
 grt::apply_cone261 $mode $::env(CAL_DIAG)/native_cone261_[pid].tsv
}
