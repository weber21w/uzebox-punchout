#!/usr/bin/env python3
"""Select the ASM foreground patch and avoid an already-certain full fallback scan."""
from pathlib import Path
import generate_native_reused_renderer as generator
import build_native_reused_renderer as base
ROOT=Path(__file__).resolve().parents[1]
original=generator.generate
def generate(out,sources,bind):
    result=original(out,sources,bind)
    runner=bind(ROOT/'src/NativeImmutableReusedFight.c').decode()
    old='if(status==PO_IMMUTABLE_REUSE_COLD){';assert runner.count(old)==1
    runner=runner.replace(old,'if(status==PO_IMMUTABLE_REUSE_COLD || PO_NativeImmutableReuse_Count(s)>64){')
    path=out/'NativeForegroundPatchedFight.c';path.write_text(runner);bind(path)
    replace={'NativeForegroundRowsPatch.c':ROOT/'src/NativeForegroundRowsPatch.s','NativeImmutableReusedFight.c':path}
    result=[replace.get(p.name,p) for p in result]
    for p in (Path(__file__),ROOT/'src/NativeForegroundRowsPatch.c'):bind(p)
    return result
if __name__=='__main__':
    generator.generate=generate
    base.main()
