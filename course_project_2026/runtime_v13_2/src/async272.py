"""Audit the metadata-driven resource fallback, never a case-name dispatch."""
import csv
from pathlib import Path
import common as c

def read(path):
 with Path(path).open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
 c.require(len(rows)==1,'Expected one current original-input feature record')
 row={k:int(v) for k,v in rows[0].items()}
 c.require(row['threshold']==4096 and row['active']==int(row['qualified_roots']>0),'Async feature decision differs')
 c.require(all(row[k]==0 for k in ('STA_Path_queries','design_writes','capacity_changes')),'Async observer changed design or queried paths')
 return row

def verify(output):
 output=Path(output);row=read(output/'diagnostics/async272.tsv')
 paths=c.read(output/'paths.json');logs=[(Path(paths['LOG_DIR'])/n).read_text('utf8',errors='replace') for n in ('5_1_grt.log','grt_pass_upper.log','grt_finalize.log')]
 c.require([s.count('ENGINE_ASYNC272 ') for s in logs]==[1,0,0],'Async check repeated outside original input process')
 c.require(('ENGINE_ASYNC272 active='+str(row['active'])+' ') in logs[0],'Metadata and applied decision differ')
 if not row['active']:
  import adaptive_entry186
  result=adaptive_entry186.verify(output)
 else:
  c.require([s.count('ENGINE_ASYNC272_STOCK_M2 ') for s in logs]==[1,0,0],'Stock M2 branch did not execute once')
  c.require(not any('ENGINE_V129_M2_APPLIED=' in s or 'ENGINE_V139_REGION mode=' in s or 'ENGINE_V180_ADAPTIVE mode=' in s for s in logs),'Extra M2 resource policy remains active')
  c.require(not (output/'capacity/adaptive180.tsv').exists() and not (output/'capacity/regional139.tsv').exists(),'Unexpected adaptive/regional allocation')
  result=dict(M2_adjustment='default_0.5',reference_adjustment='0.5',fast_pattern_retained=True,full_baseline_router_used=False,regional_redistribution=False,case_specific_policy=False,history_used=False)
 result['async272']=row
 return result
