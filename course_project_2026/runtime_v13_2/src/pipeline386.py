"""A private guide read may overlap checks; publishing always requires PASS."""
from pathlib import Path
import common as c


def events(path):
    pairs=[line.split('\t') for line in Path(path).read_text().splitlines()]
    c.require(all(len(row)==2 for row in pairs),'Malformed finalizer events')
    rows=[(k,int(v)) for k,v in pairs]
    c.require(len(rows)==len(dict(rows)) and all(a[1]<=b[1] for a,b in zip(rows,rows[1:])),
              'Repeated or nonmonotonic finalizer events')
    return dict(rows)


def collect(output):
    output=Path(output);diag=output/'diagnostics'
    parent=events(diag/'tail26_parent.tsv');child=events(diag/'tail26_child.tsv')
    c.require(list(parent)==['spawn_begin','spawn_end','checks_begin','checks_end','gate_PASS','join_begin','join_end'],
              'Finalizer parent did not consume complete checks')
    c.require(list(child)==['load_complete','before_read_guides','import_complete','release_seen','publication_allowed','before_write_db'],
              'Private guide import/publication sequence differs')
    c.require(parent['checks_end']<=parent['gate_PASS']<=child['release_seen']<=child['publication_allowed']<=child['before_write_db'],
              'Final output was written before successful checks')
    c.require((diag/'tail26.gate').read_text().strip()=='PASS' and not (diag/'tail26.gate.pending').exists(),
              'Successful atomic publication gate missing')
    for label in ('layer','diagnosis'):
        c.require((diag/'guide_checks'/(label+'.code')).read_text().strip()=='0',
                  'A mandatory guide checker did not succeed')
        c.require((diag/'checknative29'/(label+'.stderr')).stat().st_size==0,
                  'A mandatory checker emitted an error')
    overlap=max(0,min(child['import_complete'],parent['checks_end'])-
                max(child['before_read_guides'],parent['checks_begin']))/1e6
    result=dict(full_original_checks_retained=True,final_ODB_after_complete_checks=True,
        private_guide_import_speculative=True,atomic_publication_gate_verified=True,
        guide_import_seconds=(child['import_complete']-child['before_read_guides'])/1e6,
        measured_import_check_overlap_seconds=overlap,maximum_CPU_budget=8,
        original_inputs_modified=False,case_specific_policy=False)
    c.dump(diag/'pipeline386.json',result);return result
