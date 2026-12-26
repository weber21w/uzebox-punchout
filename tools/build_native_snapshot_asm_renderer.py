#!/usr/bin/env python3
"""Derive exact snapshot no-op gating, ASM sum, and the partial Visit callback."""
from pathlib import Path
import generate_native_reused_renderer as generator
import build_native_adaptive_batch_renderer as adaptive
ROOT=Path(__file__).resolve().parents[1]
def generate(out,sources,bind):
    result=adaptive.generate(out,sources,bind)
    text=(out/'NativeAdaptiveBatchedFight.c').read_text();old='u8 PO_NativeImmutableReusedFight_Visit(';assert text.count(old)==1
    text=text.replace(old,'u8 PO_NativeImmutableReusedFight_VisitReferenceUnused(')
    text='#include "NativeReusedFight.h"\nextern u8 PO_NativeImmutableReusedFight_Visit(void*,u8,u8,PO_NativeDirectRow*);\n'+text
    path=out/'NativeSnapshotFight.c';path.write_text(text);bind(path)
    result=[path if p.name=='NativeAdaptiveBatchedFight.c' else p for p in result]
    result += [ROOT/'src/NativeSnapshotSum.s',ROOT/'src/NativeImmutableSnapshotVisit.s']
    bind(Path(__file__))
    return result
def protocol(text):
    def change(old,new):
        nonlocal text
        assert text.count(old)==1,(old,text.count(old));text=text.replace(old,new)
    change('static u16 sum(const u8 *p,u16 n){u16 s=0;while(n--)s+=*p++;return s;}',
           'extern u16 PO_NativeSnapshot_Sum(const u8*,u16);\n#define sum PO_NativeSnapshot_Sum')
    change('total+=sum(w,256);if(memcmp(w,oam,256))changed=1;\n    PO_NativeRowMemo_MarkOAM(w,oam,c[1],s->mask);\n    PO_NativeRowMemo_MarkView(w[0],h[9],h[10],oam[0],c[4],c[5],s->mask);',
           'total+=sum(w,256);if(memcmp(w,oam,256)){changed=1;PO_NativeRowMemo_MarkOAM(w,oam,c[1],s->mask);}\n    if(w[0]!=oam[0] || h[9]!=c[4] || h[10]!=c[5])PO_NativeRowMemo_MarkView(w[0],h[9],h[10],oam[0],c[4],c[5],s->mask);')
    change('total+=sum(w,211);if(memcmp(w,w+211,211))changed=1;\n    PO_NativeRowMemo_MarkShadow(w,w+211,s->mask);',
           'total+=sum(w,211);if(memcmp(w,w+211,211)){changed=1;PO_NativeRowMemo_MarkShadow(w,w+211,s->mask);}')
    return text
if __name__=='__main__':
    generator.generate=generate
    path=ROOT/'tools/build_native_reused_renderer.py';source=path.read_text()
    old="bind(ROOT/'src/NativeImmutableReuse.c').decode()";assert source.count(old)==1
    source=source.replace(old,"__import__('build_native_snapshot_asm_renderer').protocol("+old+")")
    exec(compile(source,str(path),'exec'),dict(__name__='__main__',__file__=str(path)))
