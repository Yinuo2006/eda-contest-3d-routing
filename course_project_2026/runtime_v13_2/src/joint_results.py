"""Generic reporting views; no design names or quality lookup."""
import batch_results


def capacity_view(capacity):
    return dict(rows=capacity['rows'],markers=sorted([list(m[:10]) for m in capacity['markers']],key=lambda m:int(m[1])))


def work_view(row):
    return {name:[{k:r[k] for k in batch_results.WORK} for r in rows] for name,rows in row['batch_proof'].items()}
