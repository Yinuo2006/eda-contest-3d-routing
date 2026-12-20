"""Geometric load completion at fixed selected HBT sites; no RC claim.

The complete-cohort core selects the pair. Optional extra original loads may
reuse that pair only when all existing distance/detour guards hold. Extras
receive zero extra selection credit; source and return sites are frozen.
"""
import math
def expand(candidate,rows,units,size,pitch,radius_pitches):
 if radius_pitches not in (8,32) or not math.isfinite(units) or units<=0:raise ValueError('Invalid completion radius/units')
 moved=set(candidate['moved_loads']);before=set(moved)
 if len([r for r in rows if r['kind']=='D'])!=1:raise ValueError('Unique original driver required')
 dc=next(r['center'] for r in rows if r['kind']=='D')
 sc=[candidate['source_site_dbu'][i]+size[i]/2 for i in (0,1)];rc=[candidate['return_site_dbu'][i]+size[i]/2 for i in (0,1)]
 dist=lambda a,b:sum(abs(a[i]-b[i]) for i in (0,1))
 so=dist(dc,sc);trunk=dist(sc,rc);extras=[];maximum=candidate.get('maximum_extra_proxy_um',0.)
 for r in rows:
  if r['kind']!='L' or r['pin'] in moved:continue
  direct=dist(dc,r['center']);ro=dist(rc,r['center']);forced=so+trunk+ro
  if direct>=80*units and ro<=radius_pitches*pitch and forced-direct<=2*pitch and forced<=1.05*direct and direct>so+ro:
   moved.add(r['pin']);extras.append(r['pin']);maximum=max(maximum,max(0.,(forced-direct)/units))
 out=dict(candidate);out['moved_loads']=sorted(moved);out['maximum_extra_proxy_um']=maximum
 out['geometric_completion274']=dict(core_loads=len(before),additional_loads=len(extras),total_migrated_loads=len(moved),radius_pitches=radius_pitches,sites_unchanged=True,core_cohort_credit_unchanged=True,extras_get_no_positive_selection_credit=True,RC_prediction=False)
 assert before<=set(out['moved_loads']) and out['added_HBTs']==2
 return out
