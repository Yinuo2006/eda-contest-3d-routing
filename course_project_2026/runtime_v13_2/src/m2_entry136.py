"""Globally fixed bottom M2 reservation; no case-specific choices."""
from pathlib import Path
import common as c

ANCHOR = '  set_global_routing_layer_adjustment ${min_layer}-${max_layer} $adj\n'
HOOK = '  if {$min_layer eq "metal2"} {\n    if {![info exists ::async272::active]} {error ASYNC272_MISSING_ORIGINAL_DECISION}\n    if {$::async272::active} {\n      if {$adj != 0.5 || $::env(ENGINE_V129_M2) ne {stock} || [info exists ::env(ENGINE_V139_REGION)] || [info exists ::env(ENGINE_V180_ADAPTIVE)]} {error ASYNC272_BAD_STOCK_RESOURCE_STATE}\n      puts "ENGINE_ASYNC272_STOCK_M2 M2_default=0.5 spatial=on fast_pattern=retained"\n    } else {\n      set_global_routing_layer_adjustment metal2 $::env(ENGINE_V129_M2)\n      puts "ENGINE_V129_M2_APPLIED=$::env(ENGINE_V129_M2)"\n    }\n  }\n'

def rewrite(text):
    c.require(text.count(ANCHOR)==1, 'M2 layer adjustment anchor differs')
    return text.replace(ANCHOR,ANCHOR+HOOK)

def verify(output):
    import async272
    return async272.verify(output)
