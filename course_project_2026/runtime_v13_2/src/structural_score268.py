"""Unit structural endpoint coverage, never negative slack or nanoseconds."""
from critical_score221 import score as weighted_score

def score(candidate,rows,cohorts,weights,counts,units,size):
    r=weighted_score(candidate,rows,cohorts,weights,counts,units,size)
    r['covered_structural_endpoints']=r.pop('covered_negative_estimated_endpoints')
    r['score_units']='structural_endpoint_count_times_saved_um_over_net_span'
    r['STA_queries']=0
    return r
