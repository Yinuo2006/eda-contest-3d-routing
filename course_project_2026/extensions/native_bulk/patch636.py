"""Batch original die-layer and routing-queue APIs; retain every guide check."""
from pathlib import Path


def apply(program):
    src=Path(program)/'src';p=src/'route_support.py';s=p.read_text('utf8')
    a='    return text\n\n\ndef prepare():'
    assert s.count(a)==1
    hook='''    if name=='global_route_die_by_die.tcl':
        old='apply_layer_ranges $bottom_nets $bot_min $bot_max\\nset bottom_added [add_nets_to_route_from_file $list_dir/bottom_2d.txt]'
        new='::load /runtime-native/runtime636.so Runtime636\\nset bottom_added [engine_span runtime636_prepare_bottom {runtime636_prepare_die $bottom_nets $bot_min $bot_max}]'
        text=one(text,old,new)
    elif name=='global_route_single_pass.tcl':
        old='apply_layer_ranges $pass_nets $pass_min $pass_max\\nset queued [add_nets_to_route_from_file $::env(GRT_PASS_NET_LIST)]'
        new='::load /runtime-native/runtime636.so Runtime636\\nset queued [engine_span runtime636_prepare_upper {runtime636_prepare_die $pass_nets $pass_min $pass_max}]'
        text=one(text,old,new)
'''
    p.write_text(s.replace(a,hook+a),encoding='utf8')
