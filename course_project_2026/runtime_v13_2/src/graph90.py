"""Strict graph and Tcl serialization, extracted from proven web76 constructor API."""
from common import require

def tcl_word(value):
    text=str(value)
    for a,b in (("\\","\\\\"),(chr(34),"\\"+chr(34)),("$","\\$"),("[","\\["),("]","\\]"),("\n","\\n"),("\r","\\r")):
        text=text.replace(a,b)
    return chr(34)+text+chr(34)

def pair_graph(net, driver, loads, branches, index):
    pins = sorted(branches)
    require(pins, 'Empty pair cluster')
    pairs = {(tuple(p['source_site_dbu']), tuple(p['return_site_dbu'])) for p in branches.values()}
    require(len(pairs) == 1, 'A logical net may use only one pair')
    source, ret = next(iter(pairs))
    bottom, upper, returned = [net + '__MLS__S' + str(i) + suffix
                              for i, suffix in enumerate(('__BOT', '__TOP', '__BOT'))]
    return dict(nodes=[dict(id=0, name='LS_HBT_lite90_g%d_n0' % index, role='source',
                            site_dbu=list(source), upper_net=upper),
                       dict(id=1, name='LS_HBT_lite90_g%d_n1' % index, role='return',
                            site_dbu=list(ret), source_id=0, upper_net=upper, bottom_net=returned)],
        loads=pins, branches=branches, load_return_ids={p: 1 for p in pins}, added_hbts=2,
        source_subnet=bottom, subnets=[dict(name=bottom, die='bottom'), dict(name=upper, die='upper'),
                                    dict(name=returned, die='bottom')])

def validate(plan):
    seen, names, subnets, moved = set(), set(), set(), set()
    for group in plan['groups']:
        net, graph = group['net'], group['graph']
        require(net not in seen and '__MLS__' not in net, 'Repeated/non-original net')
        seen.add(net)
        require(graph['added_hbts'] == len(graph['nodes']) == 2, 'Exactly two HBTs required')
        require([n['role'] for n in graph['nodes']] == ['source', 'return'], 'Invalid HBT roles')
        source, ret = graph['nodes']
        require(ret['source_id'] == source['id'] and source['upper_net'] == ret['upper_net'], 'Broken upper net')
        require(len(graph['subnets']) == 3 and graph['subnets'][0]['name'] == graph['source_subnet'], 'Invalid subnet map')
        require(graph['loads'] == sorted(graph['branches']) == sorted(graph['load_return_ids']), 'Invalid moved-load map')
        require(set(graph['loads']) <= set(group['load_centers_dbu']), 'Unknown moved load')
        for pin, branch in graph['branches'].items():
            require(branch['source_site_dbu'] == source['site_dbu'] and branch['return_site_dbu'] == ret['site_dbu']
                    and graph['load_return_ids'][pin] == ret['id'], 'Branch uses a different pair')
        for node in graph['nodes']:
            require(node['name'] not in names, 'Repeated HBT name')
            names.add(node['name'])
        for subnet in graph['subnets']:
            require(subnet['name'] not in subnets, 'Repeated subnet')
            subnets.add(subnet['name'])
        require(not moved.intersection(graph['loads']), 'Load belongs to multiple nets')
        moved.update(graph['loads'])
    require(plan['apply'] == int(bool(seen)), 'Apply flag mismatch')
    require(plan['actual_added_hbts'] == plan['graph']['added_hbts'] == 2 * len(seen), 'Wrong total HBT count')
    require(plan['actual_added_hbts'] <= plan['requested_added_hbt_budget'], 'Budget exceeded')
    require(len(plan['original_hbts']) + plan['actual_added_hbts'] <= plan['hbt_capacity'], 'Capacity exceeded')
    require(plan['graph']['nodes'] == [n for g in plan['groups'] for n in g['graph']['nodes']], 'Aggregate nodes mismatch')
    require(plan['graph']['subnets'] == [s for g in plan['groups'] for s in g['graph']['subnets']], 'Aggregate subnets mismatch')
    require(plan['graph']['loads'] == [p for g in plan['groups'] for p in g['graph']['loads']], 'Aggregate loads mismatch')
    return dict(original_2d_nets=len(seen), added_hbts=2 * len(seen), maximum_HBTs_per_original_net=2)

def tcl(value):
    if isinstance(value, dict):
        return '[dict create ' + ' '.join(tcl_word(k) + ' ' + tcl(v) for k, v in value.items()) + ']'
    if isinstance(value, (list, tuple)):
        return '[list ' + ' '.join(tcl(v) for v in value) + ']'
    require(value is not None, 'Null Tcl value')
    return tcl_word(int(value) if isinstance(value, bool) else value)

def write_plan(path, plan):
    validate(plan)
    with path.open('x', encoding='utf-8', newline='\n') as f:
        f.write('set ::auto_mls_plan ' + tcl(plan) + '\n')
