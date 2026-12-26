#!/usr/bin/env python3
"""Keep measured dense-field rebuilds and batch moderate dirty updates."""
import json
from pathlib import Path
import generate_native_reused_renderer as generator
import build_native_batch_patch_renderer as batch
import build_native_reused_renderer as base
ROOT=Path(__file__).resolve().parents[1]
def generate(out,sources,bind):
    result=batch.generate(out,sources,bind)
    text=(out/'NativeBatchedFight.c').read_text();assert text.count('PO_NativeImmutableReuse_Count(s)>64')==2
    text=text.replace('PO_NativeImmutableReuse_Count(s)>64','PO_NativeImmutableReuse_Count(s)>127')
    path=out/'NativeAdaptiveBatchedFight.c';path.write_text(text);bind(path)
    selection=out/'adaptive-selection.json';selection.write_text(json.dumps(dict(maximum_partial_rows=127,dense_rows_use_full_producer=True,early_dense_detection_before_mapper=True),indent=2)+'\n');bind(selection);bind(Path(__file__))
    return [path if p.name=='NativeBatchedFight.c' else p for p in result]
if __name__=='__main__':
    generator.generate=generate
    base.main()
