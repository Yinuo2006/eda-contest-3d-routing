from pathlib import Path
import argparse,shutil,ast
def put(p,s):
    with p.open('w',encoding='utf8',newline='\n') as f:f.write(s)
p=argparse.ArgumentParser();p.add_argument('--base',type=Path,required=True);p.add_argument('--native',type=Path,required=True);p.add_argument('--output',type=Path,required=True);o=p.parse_args()
assert not o.output.exists(),'Use a new output directory'
assert (o.native/'runtime636.so').is_file(),'Build the module first'
shutil.copytree(o.base,o.output);src=o.output/'src'
p=src/'route_support.py';s=p.read_text(encoding='utf8');a='    return text\n\n\ndef prepare():'
hook="""    if name=='global_route_die_by_die.tcl':
        old='apply_layer_ranges $bottom_nets $bot_min $bot_max\\nset bottom_added [add_nets_to_route_from_file $list_dir/bottom_2d.txt]'
        new='::load [file join $::env(ENGINE_TOOL_ROOT) native_lib runtime636.so] Runtime636\\nset bottom_added [runtime636_prepare_die $bottom_nets $bot_min $bot_max]'
        text=one(text,old,new)
    elif name=='global_route_single_pass.tcl':
        old='apply_layer_ranges $pass_nets $pass_min $pass_max\\nset queued [add_nets_to_route_from_file $::env(GRT_PASS_NET_LIST)]'
        new='::load [file join $::env(ENGINE_TOOL_ROOT) native_lib runtime636.so] Runtime636\\nset queued [runtime636_prepare_die $pass_nets $pass_min $pass_max]'
        text=one(text,old,new)
"""
assert s.count(a)==1;put(p,s.replace(a,hook+a))
p=src/'route.sh';s=p.read_text(encoding='utf8');a='CAL_CONFIG_REL=$(case_config "$CAL_CASE")';assert s.count(a)==1;put(p,s.replace(a,'CAL_CONFIG_REL=designs/nangate45_3D/current_input/config.mk'))
p=src/'bootstrap15.py';s=p.read_text(encoding='utf8');a='    cfg = target/rel\n';assert s.count(a)==1;put(p,s.replace(a,a+'    cfg.parent.mkdir(parents=True,exist_ok=True)\n'))
shutil.copyfile(o.native/'runtime636.so',src/'native_lib/runtime636.so')
for p in src.glob('*.py'):ast.parse(p.read_text(encoding='utf8'),feature_version=(3,8))
print('Prepared relative-path course entry; no EDA run performed:',o.output)
