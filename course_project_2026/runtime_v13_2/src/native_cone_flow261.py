def instrument(text,name):
 if name not in ('global_route_die_by_die.tcl','global_route_single_pass.tcl'):return text
 text='source $::env(ENGINE_TOOL_ROOT)/native_cone261.tcl\n'+text
 needle=('configure_die_routing_layers $bot_min $bot_max\n' if name=='global_route_die_by_die.tcl' else 'configure_die_routing_layers $pass_min $pass_max\n')
 assert text.count(needle)==1
 return text.replace(needle,needle+'nativecone261::before\n')
