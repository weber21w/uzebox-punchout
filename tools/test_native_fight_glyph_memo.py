#!/usr/bin/env python3
"""Fuzz the actual linked ASM glyph memo's key, reset, epoch and AVR ABI."""
import argparse,hashlib,json,random,struct
from pathlib import Path
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('prepared','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or actual==h,path
        bindings[str(path.resolve())]=actual;return raw
    prepared=json.loads(bind(a.prepared/'validation.json'));assert prepared['passed'] and prepared['assembly_band_memo']
    for path,h in prepared['source_bindings'].items():bind(Path(path),h)
    elf=a.prepared/'rows.elf';program,symbols=load(elf);bind(elf);flash=bind(a.prepared/'rows.bin').ljust(65536,b'\0')
    glyph,work=0x640,0xa20;epoch=symbols['po_epoch']&65535;mem=bytearray(65536)
    rng=random.Random(0x4697302);maximum=maximum_stack=0;hits=misses=invalid=0;hit_clocks=[]
    def call(name,args):
        nonlocal maximum,maximum_stack
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
        _,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,hardware_stack=True,max_steps=10000)
        assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29))
        assert mem[0x5d]|mem[0x5e]<<8==4351
        allowed=set(range(work+348,work+368))|{glyph+8,0x5d,0x5e}|set(range(0x1000,4352))
        assert set(writes)<=allowed,(name,set(writes)-allowed)
        stack=[at for at in writes if at>=0x1000];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        maximum=max(maximum,clocks);return final[24]|final[25]<<8,clocks
    begin={24:work&255,25:work>>8,22:448&255,23:448>>8}
    for trial in range(7168):
        mem[:]=b'\0'*65536;mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
        mem[work:work+448]=rng.randbytes(448);before=bytes(mem[work:work+448]);assert call('PO_NativeFightRows_MemoBegin',begin)[0]&255==1
        reset=bytearray(before);reset[348]=reset[358]=0;assert mem[work:work+448]==reset
        actor=trial&1;bank=rng.randrange(4);high=rng.randrange(2);band=rng.randrange(11,28);scroll=rng.randrange(256)
        ident=rng.randrange(513);first=rng.randrange(18);token=rng.randrange(256);mem[epoch]=token
        mem[glyph:glyph+9]=struct.pack('<HH5B',0x800,0x820,5,bank,high,actor,first)
        args={24:glyph&255,25:glyph>>8,22:band,20:scroll,18:work&255,19:work>>8,16:high}
        call('PO_NativeFightGlyph_MemoStore',dict(args,**{} )|{14:ident&255,15:ident>>8,12:token})
        wanted=bytearray(reset);at=348+actor*10
        wanted[at:at+9]=bytes((167,band,scroll,bank,high,ident&255,ident>>8,first,token))
        assert mem[work:work+448]==wanted
        mem[glyph+8]=99;state=bytes(mem[work:work+448])
        actual,clocks=call('PO_NativeFightGlyph_MemoProbe',args)
        assert actual==ident and mem[glyph+8]==first and mem[work:work+448]==state
        hit_clocks.append(clocks);hits+=1;mem[glyph+8]=99
        changed=dict(args);kind=trial%8
        if kind==0:changed[22]=(band+1)&255
        elif kind==1:changed[20]=(scroll+1)&255
        elif kind==2:mem[glyph+5]=bank^1
        elif kind==3:changed[16]=high^1
        elif kind==4:mem[epoch]=(token+1)&255
        elif kind==5:mem[glyph+7]=actor^1
        elif kind==6:mem[glyph+7]=2
        else:assert call('PO_NativeFightRows_MemoBegin',begin)[0]&255==1
        assert call('PO_NativeFightGlyph_MemoProbe',changed)[0]==65535 and mem[glyph+8]==99
        misses+=1
        if (trial+1)%1024==0:print('PASS ASM band memo fuzz',trial+1,flush=True)
    state=bytes(mem[work:work+448])
    for pointer,capacity in [(0,448),*[(work,n) for n in (0,1,255,256,347,348,367)]]:
        assert call('PO_NativeFightRows_MemoBegin',{24:pointer&255,25:pointer>>8,22:capacity&255,23:capacity>>8})[0]&255==0
        assert mem[work:work+448]==state;invalid+=1
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=prepared['compiler'],
        seed=0x4697302,cases=7168,hits=hits,key_epoch_reset_misses=misses,invalid_Begin_cases=invalid,
        actual_linked_ASM=True,all_key_components_and_actors_verified=True,mandatory_Begin_reset_verified=True,
        ABI_and_memory_guards=True,maximum_hit_clocks=max(hit_clocks),maximum_call_clocks=maximum,
        maximum_component_stack_bytes=maximum_stack,assembly_saved_bytes=0,workspace_bytes=20,
        new_static_SRAM_bytes=0,new_SPI_bytes=0,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(v,indent=2)+'\n')


if __name__=='__main__':main()
