#!/usr/bin/env python3
"""Bulk canonical guide blocks; the frozen parser handles every other spelling."""
import json
import os
from pathlib import Path
import re
import sys
import time
import reference_merge34 as frozen

# Recognize only complete, contiguous canonical blocks. No empty body lines,
# extra delimiters, whitespace in net headers, or unfinished blocks accepted.
BLOCK=re.compile(r'([^\s()]+)\n\(\n(?:[^()\n]+\n)*\)\n')


def blocks(text):
    result={};position=0;count=0
    for match in BLOCK.finditer(text):
        if match.start()!=position:return None
        result[match.group(1)]=match.group(0)  # Same-file duplicate: last wins.
        position=match.end();count+=1
    if position!=len(text):return None
    return result,count


def merge(inputs,output,mode):
    if mode not in ('legacy','bulk'):raise ValueError('Unknown ENGINE_V34_MERGE_MODE')
    start=time.monotonic();merged={};counts=dict(inputs=len(inputs),fast_files=0,fallback_files=0,blocks=0)
    if mode=='legacy':
        frozen.merge_guides(inputs,output)
    else:
        for path in inputs:
            # One UTF-8/universal-newline read. No persistent cache or prior inputs.
            parsed=blocks(path.read_text(encoding='utf8'))
            if parsed is None:
                original=frozen.parse_guide_nets(path)
                selected={net:'\n'.join(lines)+'\n' for net,lines in original.items()}
                counts['fallback_files']+=1;counts['blocks']+=len(selected)
            else:
                selected,count=parsed;counts['fast_files']+=1;counts['blocks']+=count
            for net,body in selected.items():
                if net in merged:raise ValueError(f'Duplicate net {net} in merge inputs')
                merged[net]=body
        # Match Python Unicode sorting, net order, delimiters and final newline.
        with output.open('w',encoding='utf8') as f:
            f.writelines(merged[net] for net in sorted(merged))
    return dict(status='success',mode=mode,seconds=time.monotonic()-start,**counts)


def main():
    if len(sys.argv)<3:
        print(f'Usage: {sys.argv[0]} <out.guide> <in1.guide> [in2.guide ...]',file=sys.stderr)
        return 2
    mode=os.environ.get('ENGINE_V34_MERGE_MODE','legacy')
    report=merge([Path(x) for x in sys.argv[2:]],Path(sys.argv[1]),mode)
    path=os.environ.get('CAL_DIAG')
    if path:
        report['original_merger_sha256']=__import__('hashlib').sha256(Path(frozen.__file__).read_bytes()).hexdigest()
        with (Path(path)/'merge34.json').open('x',encoding='utf8') as f:json.dump(report,f,indent=2);f.write('\n')
    print(f'Merged {len(sys.argv)-2} guides -> {sys.argv[1]}')
    return 0


if __name__=='__main__':sys.exit(main())
