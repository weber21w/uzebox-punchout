#!/usr/bin/env python3
"""Compare trusted field admission with the original checked selector."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct

from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]
STATE,KEY,OUTPUT,WORK=0x640,0x680,0x700,0xa20


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepared',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True);bindings={}
    (args.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,expected=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert expected is None or digest==expected,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    built=json.loads(bind(args.prepared/'validation.json'));assert built['passed']
    for path,digest in built['source_bindings'].items():bind(path,digest)
    program,symbols=load(args.prepared/'rows.elf');bind(args.prepared/'rows.elf')
    flash=bind(args.prepared/'rows.bin').ljust(65536,b'\0')
    image=bind(ROOT/'build/native-referee-ready-allocated-v75/fight-02.bin')
    start,end,bss=(symbols[n]&65535 for n in ('__data_start','__data_end','__bss_end'))
    rng=random.Random(0x4699501);digest=hashlib.sha256();counts={};accepted=rejected=0;stack=[0,0];cycles=[0,0]
    memo_updates=memo_unchanged=0
    def invoke(entry,ram,registers,index):
        mem=bytearray(ram);bus=CacheSPI(bytearray(image),mem)
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(registers);final={}
        _,cost,_,writes,reads=run(program,symbols[entry],mem,0,0,0,0,registers=saved,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=2000000)
        assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),entry
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little') and bus.port&16 and bus.pending is None
        assert not bus.stores and bytes(bus.image)==image
        allowed=set(range(0x20,0x60))|set(range(start,bss))|set(range(STATE,STATE+28))
        allowed|=set(range(WORK,WORK+448))|set(range(KEY,KEY+7))|set(range(OUTPUT,OUTPUT+7))|set(range(0xf00,4352))
        assert set(writes)<=allowed and set(reads)<=allowed,(entry,set(writes)-allowed,set(reads)-allowed)
        for at,n in ((STATE,28),(KEY,7),(OUTPUT,7),(WORK,448)):assert mem[at-1]==mem[at+n]==165,(entry,at)
        if entry in ('PO_NativeActor_Find','PO_NativeActor_FindField'):
            assert mem[KEY:KEY+7]==ram[KEY:KEY+7] and mem[WORK+34:WORK+341]==ram[WORK+34:WORK+341]
            assert final[24] or mem[OUTPUT:OUTPUT+7]==ram[OUTPUT:OUTPUT+7]
        used=[at for at in writes if at>=0xf00]
        stack[index]=max(stack[index],4352-min(used) if used else 0);cycles[index]+=cost
        return mem,final[24],set(writes)
    seed=bytearray(65536);seed[0x5d:0x5f]=(4351).to_bytes(2,'little');seed[0x22]=0xb5
    seed[start:end]=flash[symbols['__data_load_start']:symbols['__data_load_start']+end-start]
    seed[symbols['po_epoch']&65535]=77;seed[symbols['po_native_prepare_open']&65535]=1;seed[symbols['po_opponent']&65535]=2
    for at,n in ((STATE,28),(KEY,7),(OUTPUT,7),(WORK,448)):seed[at-1:at+n+1]=b'\xa5'*(n+2)
    seed,_,_=invoke('PO_TableReset',seed,{},0)
    seed,ok,_=invoke('PO_NativeDirectMetadata_Init',seed,
        {24:STATE&255,25:STATE>>8,22:(WORK+432)&255,23:(WORK+432)>>8},0);assert ok
    stack[:]=[0,0];cycles[:]=[0,0]
    seed[WORK+357]=255;template=bytes(seed);states=[bytearray(template),bytearray(template)]
    def compare(glyph,fine,origin,scroll,sprites,label,reset=True,referee=0):
        nonlocal states,accepted,rejected,memo_updates,memo_unchanged
        if reset:states=[bytearray(template),bytearray(template)]
        key=struct.pack('<HHBBB',glyph,referee,fine,origin,16 if referee else 0)
        fg=bytes((2,scroll))+b''.join(bytes(s) for s in sprites)
        assert 2<=len(fg)<=307 and (len(fg)-2)%5==0
        for bank,tile,phase,attr,x in sprites:assert bank<32 and phase<8 and not attr&28 and 8<x<240
        regs={24:STATE&255,25:STATE>>8,22:KEY&255,23:KEY>>8,
            20:(WORK+34)&255,21:(WORK+34)>>8,18:len(fg)&255,19:len(fg)>>8,
            16:OUTPUT&255,17:OUTPUT>>8,14:WORK&255,15:WORK>>8}
        results=[]
        for index,entry in enumerate(('PO_NativeActor_FindField','PO_NativeActor_Find')):
            mem=states[index];mem[KEY:KEY+7]=key;mem[OUTPUT:OUTPUT+7]=b'\xa5'*7
            mem[WORK+34:WORK+341]=fg+b'\xa5'*(307-len(fg))
            states[index],ok,writes=invoke(entry,mem,regs,index)
            results.append((bool(ok),bytes(states[index][OUTPUT:OUTPUT+7]),states[index][STATE+27]))
            if not index:
                memo_updates+=bool(writes&{WORK+357,WORK+367});memo_unchanged+=not bool(writes&{WORK+357,WORK+367})
        assert results[0]==results[1],(label,glyph,fine,origin,scroll,sprites,results)
        accepted+=results[0][0];rejected+=not results[0][0];counts[label]=counts.get(label,0)+1
        digest.update(key+struct.pack('<H',len(fg))+fg+bytes((results[0][0],results[0][2]))+results[0][1])
    classes=symbols['po_native_solo_classes']
    for glyph in range(1,classes+1):
        for fine in range(8):compare(glyph,fine,11,176,[],'catalog')
    for origin in range(9,17):
        for scroll in (0,1,120,135,176,216,224,255):
            for x in (9,16,88,96,104,143,216,239):
                for attr in (0,32):
                    compare(1,0,origin,scroll,[(31,0,0,attr,x)],'geometry')
    for glyph in (0,classes+1,255,256,512):
        for fine in (0,7):compare(glyph,fine,11,176,[],'unsupported')
    for i in range(512):
        glyph=rng.randrange(1,classes+1);origin=rng.randrange(9,17);scroll=rng.randrange(256)
        sprites=[(rng.randrange(32),rng.randrange(256),rng.randrange(8),
            rng.randrange(4)|(rng.randrange(2)<<5)|(rng.randrange(4)<<6),rng.randrange(9,240))
            for _ in range(rng.choice((0,1,2,8,16,61)))]
        for fine in range(8):compare(glyph,fine,origin,scroll,sprites,'seeded-sequences',reset=not fine)
    for referee in (1,17,255):
        for glyph in (0,1):
            for fine in range(8):compare(glyph,fine,0 if not glyph else 11,176,[],'referee-fallback',referee=referee)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py'):bind(path)
    for path,sha in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==sha,path
    result=dict(passed=True,component_only=True,ship_eligible=False,cases=sum(counts.values()),
        cases_by_kind=counts,accepted=accepted,rejected=rejected,seed=0x4699501,seeded_sequence_cases=4096,
        supported_classes=classes,executed_original_selector=True,normalized_foreground_contract=True,
        sequential_width_changes=True,ABI_canaries_and_immutable_input=True,unchanged_SPI=True,
        memo_updates=memo_updates,memo_unchanged=memo_unchanged,maximum_stack_bytes=stack,
        total_selector_clocks=cycles,result_sha256=digest.hexdigest(),source_bindings=bindings)
    (args.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS exact admission',result['cases'],'accepted',accepted,'stack',stack,flush=True)


if __name__=='__main__':main()
