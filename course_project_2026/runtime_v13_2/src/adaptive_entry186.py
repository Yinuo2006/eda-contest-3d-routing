"""Audit the coarse native regime from this call's resource fields only."""
import csv,math
from pathlib import Path
import common as c

def verify(output):
 output=Path(output);paths=c.read(output/'paths.json')
 logs=[(Path(paths['LOG_DIR'])/n).read_text('utf8',errors='replace') for n in
       ('5_1_grt.log','grt_pass_upper.log','grt_finalize.log')]
 c.require([s.count('ENGINE_V129_M2_APPLIED=') for s in logs]==[1,0,0],
           'M2 reference adjustment not exactly once on bottom')
 c.require('ENGINE_V129_M2_APPLIED=0.75' in logs[0],'Wrong .75 reference')
 with (output/'capacity/adaptive180.tsv').open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
 c.require(len(rows)==1,'Missing/duplicate native adaptive record');row=rows[0]
 for k in ('pin90','h90','v90','pressure','threshold','effective_reservation'):row[k]=float(row[k])
 for k in ('compatible','finite','strong','reference_hash','strong_hash'):row[k]=int(row[k])
 c.require(row['mode']=='wire_pressure' and row['threshold']==1.5,'Adaptive mode/threshold differs')
 valid=all(math.isfinite(row[k]) for k in ('pin90','h90','v90')) and row['pin90']>0 and row['h90']>=0 and row['v90']>=0
 ratio=max(row['h90'],row['v90'])/row['pin90'] if valid else 0
 finite=valid and math.isfinite(ratio)
 c.require(bool(row['finite'])==finite,'Native finite-input status differs')
 c.require(math.isclose(row['pressure'],ratio if finite else 0,rel_tol=1e-12,abs_tol=1e-15),'Native pressure differs')
 strong=finite and bool(row['compatible']) and ratio>=1.5
 c.require(bool(row['strong'])==strong and row['effective_reservation']==(.80 if strong else .75),'Native coarse regime differs')
 return dict(M2_adjustment='native_feature_adaptive',reference_adjustment='0.75',
  effective_reservation=row['effective_reservation'],bottom_applied_once=True,upper_unchanged=True,
  case_specific_policy=False,history_used=False,adaptive180=row)
