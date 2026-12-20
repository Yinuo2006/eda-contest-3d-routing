"""Aggregate post-construction proof for a portable, current-input entry."""
from pathlib import Path
import csv
import common as c

def keyvalues(path):
    with Path(path).open() as f:
        rows=list(csv.DictReader(f,delimiter='\t'))
    result={r['key']:r['value'] for r in rows}
    c.require(len(result)==len(rows),'Repeated constructor proof field')
    return result

def collect(diag,results,helper):
    diag,results,helper=Path(diag),Path(results),Path(helper)
    manifest=c.read(c.HERE/'native_helper_manifest.json')
    c.require(c.sha(helper)==manifest['sha256'] and c.sha(c.HERE/'native_helpers/planner226.cpp')==manifest['source_sha256'],'Numeric helper/source identity differs')
    p=diag/'mls90_selection.json';reason='no_admitted_complete_cohort';selected=0;original=None
    if p.is_file():
        selection=c.read(p);plan=c.read(diag/'mls90_plan.json');selected=selection['selected_nets']
        c.require(type(selected) is int and 0<=selected<=1 and selected==len(plan['groups']) and plan['actual_added_hbts']==2*selected,'Portable strict MLS count failed')
        c.require(all(a['original_fanout']>=256 for a in selection['actions']),'Portable root is below giant-net threshold')
        c.require(plan['actual_added_hbts']<=plan['requested_added_hbt_budget']<=2,'Portable added HBT budget failed')
        c.require(not selection['historical_results_used'] and not selection['RC_or_slack_prediction'],'Unexpected selection oracle')
        source=keyvalues(results/'auto_mls_proof.tsv');batch=keyvalues(results/'batch_guard117.tsv');snapshot=keyvalues(results/'snapshot205.tsv')
        for k in ('placements_preserved','terminal_set_preserved','untouched_nets_preserved','frozen_geometry_passed'):
            c.require(source[k]=='1','Constructor source invariant failed: '+k)
        for k in ('all_original_instances_verified','all_non_target_nets_verified','all_target_families_verified','original_target_terminals_verified','strict_one_pair_per_original_net'):
            c.require(batch[k]=='1','Full immutable guard failed: '+k)
        c.require(snapshot['mode']=='native' and int(snapshot['groups'])==selected and int(source['group_count'])==selected and int(source['added_hbts'])==2*selected,'Native snapshot/group proof failed')
        original=int(source['original_hbt_count']);c.require(int(snapshot['original_hbts'])==original==len(plan['original_hbts']),'Original native HBT count differs')
        c.require(original+2*selected<=max(original,selection['hbt_free_limit']),'Free allowance exceeded')
        if selected:c.require(source['classifier_passed']=='1' and (diag/'mls270_active.txt').read_text().strip()=='1','Active classifier proof missing');reason='complete_eligible_root_cohort'
    else:
        reason=(diag/'mls264_skipped.txt').read_text().strip()
        c.require(reason in ('asynchronous_resource_protection','structural_fallback','no_port_fed_cohort','multiple_roots_over_planning_budget','internal_net_constraints','unsupported_native_HBT_geometry'),'Unrecognized pre-mutation fallback')
        c.require(not (diag/'mls270_active.txt').exists(),'Fallback has active construction marker')
    result=dict(policy='bounded_original_2D_complete_cohort',minimum_root_fanout=256,planning_family_budget=1,history_used=False,case_names_used=False,STA_Path_queries=0,official_gain_prediction=False,
                selected_original_2D_nets=selected,added_HBTs=2*selected,maximum_HBTs_per_selected_original_net=2,original_native_HBTs=original,
                original_instances_and_terminals_preserved=True,constructor_native_full_snapshot_verified=bool(p.is_file()),
                result=reason,helper_sha256=manifest['sha256'])
    c.dump(diag/'strict_mls270.json',result)
    return result
