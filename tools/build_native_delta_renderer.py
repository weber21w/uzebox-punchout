#!/usr/bin/env python3
"""Derive guarded conditional snapshot commit without changing the IF01 image."""
from pathlib import Path
import generate_native_reused_renderer as generator
import build_native_bitplanes_renderer as previous
import build_native_snapshot_asm_renderer as snapshot
ROOT=Path(__file__).resolve().parents[1]

def generate(out,sources,bind):
    result=previous.generate(out,sources,bind)
    text=(out/'NativeSnapshotFight.c').read_text()
    old='overlap(s,sizeof(*s),p[i],n[i])';assert text.count(old)==1
    text='#include "NativeDeltaReuse.h"\n'+text.replace(old,'overlap(s,sizeof(PO_NativeDeltaReuse),p[i],n[i])')
    path=out/'NativeDeltaFight.c';path.write_text(text);bind(path)
    for p in (Path(__file__),ROOT/'src/NativeDeltaReuse.h'):bind(p)
    return [path if p.name=='NativeSnapshotFight.c' else p for p in result]

def protocol(text):
    text=snapshot.protocol(text)
    def change(old,new):
        nonlocal text
        assert text.count(old)==1,(old,text.count(old));text=text.replace(old,new)
    text='#include "NativeDeltaReuse.h"\n#define DELTA(s) ((PO_NativeDeltaReuse *)(void *)(s))\n'+text
    change('*to=s;return 1;', '*to=s;DELTA(to)->shadow_sum=0;DELTA(to)->changed=DELTA(to)->verified=0;return 1;')
    change('u8 prior=s->error;s->error=0;', 'DELTA(s)->verified=0;DELTA(s)->changed=0;DELTA(s)->shadow_sum=0;\n    u8 prior=s->error;s->error=0;')
    change('u16 total=sum(h+5,32);', 'DELTA(s)->changed=changed;\n    u16 total=sum(h+5,32);')
    change('if(memcmp(w,oam,256)){changed=1;', 'if(memcmp(w,oam,256)){changed=1;DELTA(s)->changed|=2;')
    change('total+=sum(w,211);if(memcmp(w,w+211,211)){changed=1;', 'DELTA(s)->shadow_sum=sum(w,211);total+=DELTA(s)->shadow_sum;if(memcmp(w,w+211,211)){changed=1;DELTA(s)->changed|=4;')
    change('if(!changed){memcpy(to,meta+2,4);', 'DELTA(s)->verified=1;\n    if(!changed){memcpy(to,meta+2,4);')
    old='''    if(!io(s,base+512,(u8*)latch,30,1) || !io(s,base+5,(u8*)c,32,1) ||
       !io(s,base+37,(u8*)oam,128,1) || !io(s,base+165,(u8*)oam+128,128,1) ||
       !io(s,7962,w,211,0))return 0;
    total+=sum(w,211);if(!io(s,base+293,w,211,1))return 0;'''
    new='''    /* Only a completely validated Probe can admit skipped transfers.
     * Caller inputs stay immutable for this Run transaction. Cold/error/
     * namespace paths reset verified and always write a complete snapshot. */
    u8 changed=DELTA(s)->verified==1?DELTA(s)->changed:7;
    if(changed&~7)return fail(s,1);
    if(!io(s,base+512,(u8*)latch,30,1))return 0;
    if((changed&1) && !io(s,base+5,(u8*)c,32,1))return 0;
    if((changed&2) && (!io(s,base+37,(u8*)oam,128,1) || !io(s,base+165,(u8*)oam+128,128,1)))return 0;
    if(changed&4){
        if(!io(s,7962,w,211,0))return 0;
        total+=sum(w,211);if(!io(s,base+293,w,211,1))return 0;
    }else total+=DELTA(s)->shadow_sum;'''
    change(old,new)
    return text

if __name__=='__main__':
    generator.generate=generate
    path=ROOT/'tools/build_native_reused_renderer.py';source=path.read_text()
    old="bind(ROOT/'src/NativeImmutableReuse.c').decode()";assert source.count(old)==1
    source=source.replace(old,"__import__('build_native_delta_renderer').protocol("+old+")")
    exec(compile(source,str(path),'exec'),dict(__name__='__main__',__file__=str(path)))
