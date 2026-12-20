from pathlib import Path
import json,statistics
h=Path(__file__).resolve().parents[1]/'evidence'
d=json.loads((h/'final_scores.json').read_text(encoding='utf8'));w=[.25,.2,.25,.1,.1,.1]
means=[sum(r[i] for r in d['public'])/8 for i in range(1,7)]
s=sum(a*b for a,b in zip(w,means));f=(8*s-120)/12
assert round(f,2)==9.5
print('Public8 means:',dict(zip(d['columns'][1:],means)))
print('Public8 weighted mean:',s,'Final12 score:',f)
for name in ('runtime636','runtime637_cross','runtime631_4'):
 x=json.loads((h/(name+'_result.json')).read_text(encoding='utf8'))['experiment/comparison.json']
 for case,g in x['cases'].items():
  for mode,v in g['summary'].items():
   if mode=='control':continue
   diffs=v['paired_delta_seconds'];assert statistics.median(diffs)==v['median_paired_delta_seconds']
   print(name,case,mode,'saved_seconds',-statistics.median(diffs),'faster',sum(v<0 for v in diffs),'/',len(diffs))
q=json.loads((h/'runtime635_quality_result.json').read_text(encoding='utf8'))['experiment/comparison.json']['arms'][0]
assert q['metrics']['legal'] and q['metrics']['legality_error_count']==0
print('BPBE formal metrics:',q['metrics'])
print('Quality delta excluding Runtime/HBT:',q['quality_score_delta_excluding_Runtime_HBT'])
