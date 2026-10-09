import json
import sys

d = json.load(open(sys.argv[1], encoding="utf-8"))
keys = [
    "tns_ns",
    "wns_ns",
    "drc",
    "drt_wirelength_um",
    "hbt_count",
    "evaluator_runtime_seconds",
    "legal",
]
print("\t".join(str(d.get(k, "")) for k in keys))
