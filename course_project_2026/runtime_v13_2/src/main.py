#!/usr/bin/env python3
"""Exact four-argument website interface; fixed case-independent batched-pattern policy."""
import argparse,sys,time
from pathlib import Path
sys.dont_write_bytecode=True
import common as c
import run_general

def main():
 start=time.monotonic();p=argparse.ArgumentParser()
 p.add_argument('input_dir',type=Path);p.add_argument('output_dir',type=Path)
 p.add_argument('platform_dir',type=Path);p.add_argument('threads',type=int);o=p.parse_args()
 c.require(o.threads>=8,'Need at least eight available CPU slots')
 root=Path(__file__).resolve().parents[1];identity=c.read(root/'native_manifest.json')
 c.require(c.sha(root/'bin/openroad.real')==identity['relocated_binary_sha256'],'Bundled binary differs')
 o.binary=root/'bin/openroad';o.policy='far8';o.timeout=1800
 import scratch_entry185
 code=scratch_entry185.run(o)
 row=c.read(o.output_dir/'entry_record74.json')
 row.update(website_wrapper_wall_seconds=time.monotonic()-start,actual_CPU_budget=8,available_CPU_budget=o.threads)
 c.dump(o.output_dir/'website_entry.json',row)
 return code
if __name__=='__main__':sys.exit(main())
