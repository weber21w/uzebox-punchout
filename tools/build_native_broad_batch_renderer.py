#!/usr/bin/env python3
"""Use the checked batched dirty path for all144 rows, not only small changes."""
import json
from pathlib import Path
import generate_native_reused_renderer as generator
import build_native_batch_patch_renderer as batch
import build_native_reused_renderer as base
ROOT=Path(__file__).resolve().parents[1]
def generate(out,sources,bind):
    result=batch.generate(out,sources,bind)
    text=(out/'NativeBatchedFight.c').read_text()
    old='if(status==PO_IMMUTABLE_REUSE_COLD || PO_NativeImmutableReuse_Count(s)>64){';assert text.count(old)==1
    text=text.replace(old,'if(status==PO_IMMUTABLE_REUSE_COLD){')
    old='if(PO_NativeImmutableReuse_Count(s)>64){';assert text.count(old)==1
    text=text.replace(old,'if(PO_NativeImmutableReuse_Count(s)>144){')
    path=out/'NativeBroadBatchedFight.c';path.write_text(text);bind(path)
    selection=out/'broad-selection.json';selection.write_text(json.dumps(dict(maximum_partial_rows=144,cold_namespace_still_full=True),indent=2)+'\n');bind(selection);bind(Path(__file__))
    return [path if p.name=='NativeBatchedFight.c' else p for p in result]
if __name__=='__main__':
    generator.generate=generate
    base.main()
