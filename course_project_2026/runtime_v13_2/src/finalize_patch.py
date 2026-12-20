"""Ablate only post-route STA diagnostics; submission/guide checks stay intact."""
import common as c

MODES=('control','no_ref','lean')
REF='engine_span finalize_reference_sdc {source [file join $::env(SCRIPTS_DIR) "write_ref_sdc.tcl"]}'
EST='''if {[catch {engine_span finalize_estimate {estimate_parasitics -global_routing}} err]} {
  puts "WARN: estimate_parasitics after read_guides failed: $err"
}'''


def rewrite(text):
    c.require(text.count(REF)==1 and text.count(EST)==1,'Unknown profiled finalizer anchors')
    pre='''# V14: post-route diagnostics ablation, with all routing/guide/clock operations retained.
if {![info exists ::env(ENGINE_V14_FINALIZE_MODE)]} {error "Missing V14 finalizer mode"}
set engine_finalize_mode $::env(ENGINE_V14_FINALIZE_MODE)
if {$engine_finalize_mode ni {control no_ref lean}} {error "Invalid V14 finalizer mode"}
puts "ENGINE_V14_FINALIZE mode=$engine_finalize_mode ref_sdc=[expr {$engine_finalize_mode eq {control}}] estimate=[expr {$engine_finalize_mode ne {lean}}]"
'''
    text=text.replace(REF,'if {$engine_finalize_mode eq {control}} {\n  '+REF+'\n}')
    text=text.replace(EST,'if {$engine_finalize_mode ne {lean}} {\n'+EST+'\n}')
    return pre+text
