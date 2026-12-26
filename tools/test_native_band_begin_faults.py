#!/usr/bin/env python3
"""Inject receive-boundary epoch/close faults into actual band mapper IO."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

if __name__=='__main__':
    base=ROOT/'tools/test_native_mapper_begin_faults.py';source=base.read_text()
    source=source.replace('PO_NativeMapperBatch_','PO_NativeFieldBatch_')
    old='set(range(work,work+432))';assert source.count(old)==1
    # Field Begin now also invalidates the admission memo inside this range.
    old='    for path,h in bindings.items():assert';assert source.count(old)==1
    source=source.replace(old,"    bind(ROOT/'tools/test_native_band_begin_faults.py')\n"+old)
    exec(compile(source,str(base),'exec'),dict(__name__='__main__',__file__=str(base)))
