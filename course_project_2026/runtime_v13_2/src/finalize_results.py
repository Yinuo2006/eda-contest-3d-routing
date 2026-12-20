"""Byte-identical submission gate and repeated full-entry timings."""
from pathlib import Path
import re
import statistics
import common as c
import direct_grt
import joint_results as j


def proof(folder,row,mode,expected_scripts=direct_grt.SCRIPTS):
    c.require(mode in ('control','no_ref','lean'),'Invalid mode')
    root=Path(folder);proc=root/'diagnostics/processes'
    records=[c.read(p) for p in sorted(proc.glob('*.json'))]
    c.require(sorted(r['script'] for r in records)==sorted(expected_scripts),'Missing finalizer process evidence')
    c.require(all(r.get('finalize_mode')==mode for r in records),'Actual finalizer environment differs')
    logs=Path(c.read(root/'submission_output/paths.json')['LOG_DIR'])
    text=(logs/'grt_finalize.log').read_text('utf-8',errors='replace')
    markers=re.findall(r'^ENGINE_V14_FINALIZE mode=(control|no_ref|lean) ref_sdc=([01]) estimate=([01])$',text,re.M)
    c.require(markers==[(mode,str(int(mode=='control')),str(int(mode!='lean')))],'Actual finalizer marker differs')
    spans=row['profile_spans']
    count=lambda label:sum(p['label']==label for p in spans)
    for name in ('finalize_read_guides','finalize_write_db','finalize_subprocess','guide_validation'):
        c.require(count(name)==1,'Required finalizer/guide-check call missing: '+name)
    c.require(count('finalize_ideal_clock')+count('finalize_propagated_clock')==1,'Clock mode operation missing')
    c.require(count('finalize_estimate')==int(mode!='lean') and count('finalize_reference_sdc')==int(mode=='control'),
              'Finalizer operation set differs')
    for p in spans:
        if p['label'].startswith('finalize_'):
            c.require(p['return_code']==0 or (p['label']=='finalize_estimate' and p['caught_by_original_flow']),
                      'Unexpected finalization error')
    return dict(mode=mode,actual_all_four_processes_verified=len(expected_scripts)==4,
        actual_all_expected_processes_verified=True,process_count=len(expected_scripts),full_guide_validation_retained=True,
        read_guides_and_clock_and_write_db_retained=True,estimate_executed=mode!='lean',reference_diagnostic_executed=mode=='control')


def equivalence(ref,row):
    checks=dict(ODB_byte_equal=row['ODB_sha256']==ref['ODB_sha256'],
        guide_byte_equal=row['guide_sha256']==ref['guide_sha256'],physical_guide_audit_equal=row['audit']==ref['audit'],
        spatial_capacities_equal=j.capacity_view(row['capacity'])==j.capacity_view(ref['capacity']),
        search_and_commit_work_equal=j.work_view(row)==j.work_view(ref),
        policy_counters_equal=row['policy_proof']==ref['policy_proof'],screen_proxies_equal=row['screen_proof']==ref['screen_proof'],
        guide_census_equal=row['guide_proxy']==ref['guide_proxy'],
        vars_equal=all(row['vars_equivalence'].get(k) is True for k in
            ('three_output_files_byte_equal','entry_vars_sh_byte_equal','actual_entry_three_outputs_byte_equal')))
    return dict(equivalent=all(checks.values()),checks=checks,
        differences=[k for k,v in checks.items() if not v],expected_ODB_sha256=ref['ODB_sha256'],actual_ODB_sha256=row['ODB_sha256'])


def timings(rounds,role):
    complete=[r for r in rounds if all(r['arms'].get(k,{}).get('equivalence',{}).get('equivalent') for k in ('control',role))]
    pairs=[]
    for rd in complete:
        a,b=(rd['arms'][k] for k in ('control',role))
        pairs.append(dict(round=rd['round'],control_entry=a['entry']['wall_seconds'],trial_entry=b['entry']['wall_seconds'],
            entry_reduction_percent=100*(1-b['entry']['wall_seconds']/a['entry']['wall_seconds'])))
    result=dict(pairs=pairs,equivalent_pairs=len(pairs),speed_measurement_only=True,official_evaluations=0,
        statistical_significance_claimed=False)
    if not pairs:return result
    result['median_paired_entry_reduction_percent']=statistics.median(x['entry_reduction_percent'] for x in pairs)
    result['pairs_faster']=sum(x['entry_reduction_percent']>0 for x in pairs)
    result['median_entry_seconds']={k:statistics.median(rd['arms'][k]['entry']['wall_seconds'] for rd in complete) for k in ('control',role)}
    result['span_medians']={k:{label:statistics.median(sum(x['seconds'] for x in rd['arms'][k]['profile_spans'] if x['label']==label)
        for rd in complete) for label in ('guide_validation','finalize_subprocess','finalize_estimate','finalize_reference_sdc')}
        for k in ('control',role)}
    result['worth_followup']=len(pairs)>=2 and result['pairs_faster']==len(pairs) and result['median_paired_entry_reduction_percent']>=5
    return result
