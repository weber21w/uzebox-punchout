#!/usr/bin/env python3
"""Derive v115 renderer with bit-parallel first-eight sprite evaluation."""
from pathlib import Path
import generate_native_reused_renderer as generator
import build_native_snapshot_asm_renderer as snapshot
ROOT=Path(__file__).resolve().parents[1]

def generate(out,sources,bind):
    result=snapshot.generate(out,sources,bind)
    assert sum(p.name=='NativeFieldBands.s' for p in result)==1
    for p in (ROOT/'src/NativeFieldBitplanes.inc',ROOT/'tools/generate_native_field_bitplanes.py',Path(__file__)):bind(p)
    return [ROOT/'src/NativeFieldBitplanes.s' if p.name=='NativeFieldBands.s' else p for p in result]

if __name__=='__main__':
    generator.generate=generate
    path=ROOT/'tools/build_native_reused_renderer.py';source=path.read_text()
    old="bind(ROOT/'src/NativeImmutableReuse.c').decode()";assert source.count(old)==1
    source=source.replace(old,"__import__('build_native_snapshot_asm_renderer').protocol("+old+")")
    exec(compile(source,str(path),'exec'),dict(__name__='__main__',__file__=str(path)))
