#!/usr/bin/env python3
"""Execute memo keys against original ASM and an independent ordered-key oracle."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from native_row_inputs import foreground_key
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]
SOURCE,EVENTS,OAM,WORK,OUTPUT=0x640,0x700,0x900,0xa20,0xc00


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={}
    (args.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or expected==digest,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    built=json.loads(bind(args.prepared/'validation.json'));assert built['passed']
    for path,digest in built['source_bindings'].items():bind(path,digest)
    program,symbols=load(args.prepared/'rows.elf');bind(args.prepared/'rows.elf')
    flash=bind(args.prepared/'rows.bin').ljust(65536,b'\0')
    rng=random.Random(0x4699301);mem=None;maxstack=0;hits=misses=calls=fields=0;totals={};digest=hashlib.sha256()
    start,end,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
    def put(name,value):mem[symbols[name]&65535]=value
    def call(name,arguments):
        nonlocal maxstack,calls,hits,misses
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(arguments);final={};entered=[]
        def observe(pc,cycles,registers,memory):
            if pc==symbols['PO_NativeFieldForeground']:entered.append(pc)
        _,cycles,_,writes,reads=run(program,symbols[name],mem,0,0,0,0,registers=saved,registers_out=final,
            flash=flash,hardware_stack=True,instruction_hook=observe,max_steps=1000000)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),name
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        allowed=set(range(0x20,0x60))|set(range(start,bss))|set(range(0xf00,4352))
        for at,n in ((SOURCE,8),(EVENTS,18),(OAM,256),(WORK,448),(OUTPUT,307)):allowed.update(range(at,at+n))
        assert set(writes)<=allowed and set(reads)<=allowed,(name,set(writes)-allowed,set(reads)-allowed)
        for at,n in ((SOURCE,8),(EVENTS,18),(OAM,256),(WORK,448),(OUTPUT,307)):
            assert mem[at-1]==mem[at+n]==165,(name,hex(at),'canary')
        stack=[at for at in writes if at>=0xf00];maxstack=max(maxstack,4352-min(stack) if stack else 0)
        if name=='PO_NativeFieldForeground_Memo':
            calls+=1;hits+=not entered;misses+=bool(entered)
            if not entered:assert not (set(writes)&set(range(WORK+34,WORK+341)))
        return (final[24] if name=='PO_NativeForeground_Events' else final[24]|final[25]<<8),cycles
    def arguments(to=WORK+34,capacity=307):
        return {24:SOURCE&255,25:SOURCE>>8,22:to&255,23:to>>8,20:capacity&255,21:capacity>>8,18:WORK&255,19:WORK>>8}
    def prepare(oam,height,low,high,match):
        nonlocal mem,fields
        mem=bytearray(65536);mem[start:end]=flash[symbols['__data_load_start']:symbols['__data_load_start']+end-start]
        mem[0x5d:0x5f]=(4351).to_bytes(2,'little');put('po_epoch',77);put('po_native_prepare_open',1)
        for at,n in ((SOURCE,8),(EVENTS,18),(OAM,256),(WORK,448),(OUTPUT,307)):mem[at-1:at+n+1]=b'\xa5'*(n+2)
        mem[OAM:OAM+256]=oam;mem[SOURCE:SOURCE+8]=struct.pack('<H6B',OAM,80,height,low,high,match,176)
        mem[WORK+388:WORK+391]=EVENTS.to_bytes(2,'little')+b'\0'
        mem[WORK+428:WORK+432]=bytes((height|192,77,OAM&255,OAM>>8))
        for band in range(10,28):
            mask=0
            for i in range(3,64):
                top=oam[4*i]+1
                if 8<oam[4*i+3]<240 and top<=band*8+7 and top+height>band*8:mask|=1<<(i>>3)
            mem[WORK+370+band-10]=mask
        before=bytes(mem[OAM:OAM+256])
        assert call('PO_NativeForeground_Events',{24:SOURCE&255,25:SOURCE>>8,22:EVENTS&255,23:EVENTS>>8})[0]==1
        expected=bytearray(18);expected[0]=1
        for i in range(3,64):
            if not 8<oam[4*i+3]<240:continue
            top=oam[4*i]+1
            for y in (top,top+8,*((top+16,) if height==16 else ())):
                if 80<=y<224:expected[(y-80)>>3]|=1<<((y-80)&7)
        assert mem[EVENTS:EVENTS+18]==expected and mem[OAM:OAM+256]==before
        fields+=1
    def compare(oam,height,low,high,match,y,label,scroll=None,to=WORK+34):
        if scroll is None:
            split=oam[0]+2;scroll=176 if y<split else ((176&248)|(139&7)) if y==split else 139
        mem[SOURCE+2]=y;mem[SOURCE+7]=scroll
        source=bytes(mem[SOURCE:SOURCE+8]);event=bytes(mem[EVENTS:EVENTS+18]);old_oam=bytes(mem[OAM:OAM+256])
        want=bytes((match,scroll))+foreground_key(oam,height,low,high,y)
        got,cycles=call('PO_NativeFieldForeground_Memo',arguments(to));assert got==len(want) and mem[to:to+got]==want,(label,y,got,want.hex())
        ref,oldcycles=call('PO_NativeFieldForeground',arguments(OUTPUT));assert ref==got and mem[OUTPUT:OUTPUT+ref]==want
        assert mem[SOURCE:SOURCE+8]==source and mem[EVENTS:EVENTS+18]==event and mem[OAM:OAM+256]==old_oam
        tally=totals.setdefault(label,dict(cases=0,memo_clocks=0,reference_clocks=0))
        tally['cases']+=1;tally['memo_clocks']+=cycles;tally['reference_clocks']+=oldcycles
        digest.update(bytes((height,low,high,match,y,scroll))+struct.pack('<H',got)+want)

    for top in range(256):
        for height in (8,16):
            oam=bytearray((255,0,0,0))*64
            for i,x in zip((0,1,2,3,7,8,15,16,63),(9,239,9,8,9,239,240,239,9)):
                oam[4*i:4*i+4]=bytes((top,(i*37+top)&255,128 if i&1 else 0,x))
            low,high,match=top&31,(top*7)&31,top%14;prepare(oam,height,low,high,match)
            points={80,81,87,88,89,135,136,191,192,222,223}
            for boundary in (top+1,top+9,top+height+1):
                points.update(y for y in (boundary-1,boundary,boundary+1) if 80<=y<224)
            for y in sorted(points):compare(oam,height,low,high,match,y,'all-Y-edges')
    for top in (79,86,87,134,190,222):
        for height in (8,16):
            oam=bytes(v for i in range(64) for v in (top,(i*31)&255,(i*37)&255,9+(i*11)%231))
            prepare(oam,height,31,17,13)
            for y in range(80,224):compare(oam,height,31,17,13,y,'dense61')
    for i in range(64):
        oam=bytes(rng.randrange(256) for _ in range(256));height=rng.choice((8,16))
        low,high,match=rng.randrange(32),rng.randrange(32),rng.randrange(14)
        prepare(oam,height,low,high,match);begin=rng.randrange(80,161)
        for y in range(begin,begin+64):compare(oam,height,low,high,match,y,'seeded-sequences')
    # A noncanonical destination that overlaps the memo's key must invalidate
    # it. The next canonical call regenerates the complete exact key.
    oam=bytes((255,0,0,0))*64;prepare(oam,16,31,31,2)
    compare(oam,16,31,31,2,100,'overlap-destination')
    compare(oam,16,31,31,2,101,'overlap-destination',to=WORK+35)
    assert mem[WORK+390]==0
    compare(oam,16,31,31,2,102,'overlap-destination')
    base=bytes(mem);invalid=0
    for kind,at,value in (('source',2,79),('source',2,224),('source',3,9),('source',4,32),
        ('source',5,32),('source',6,14),('global',0,0),('global',1,78),('header',428,0),('header',429,78)):
        mem[:]=base;mem[SOURCE+2]=103
        if kind=='source':mem[SOURCE+at]=value
        elif kind=='global':put('po_epoch' if at else 'po_native_prepare_open',value)
        else:mem[WORK+at]=value
        # Run the unchanged reference first, with a separate destination.
        ref,_=call('PO_NativeFieldForeground',arguments(OUTPUT));old=bytes(mem[WORK+34:WORK+341])
        got,_=call('PO_NativeFieldForeground_Memo',arguments())
        assert got==ref==65535 and mem[WORK+34:WORK+341]==old,(kind,at,value,got,ref)
        invalid+=1
    for path in (Path(__file__),ROOT/'tools/native_row_inputs.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,sha in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha,path
    result=dict(passed=True,component_only=True,ship_eligible=False,fields=fields,calls=calls,hits=hits,misses=misses,
        invalid_cases=invalid,seed=0x4699301,seeded_sequence_keys=4096,maximum_stack_bytes=maxstack,totals=totals,
        executed_original_ASM_reference=True,independent_ordered_key_and_event_oracles=True,
        no_key_writes_on_hits=True,ABI_canaries_and_immutable_input=True,result_sha256=digest.hexdigest(),source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS foreground memo',calls,'hits',hits,'misses',misses,'stack',maxstack,flush=True)


if __name__=='__main__':main()
