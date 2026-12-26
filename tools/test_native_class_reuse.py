#!/usr/bin/env python3
"""Execute private class-reuse gates and exact permitted writes on AVR."""
import argparse
import hashlib
import json
from pathlib import Path
import random
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]
FRAME,WORK=0x700,0xa20


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepared',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert h is None or digest==h,path
        assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    built=json.loads(bind(a.prepared/'validation.json'));assert built['passed']
    for path,h in built['source_bindings'].items():bind(path,h)
    program,symbols=load(a.prepared/'rows.elf');bind(a.prepared/'rows.elf')
    flash=bind(a.prepared/'rows.bin').ljust(65536,b'\0')
    rng=random.Random(0x4699701);counts={};reused=0;clocks=0;digest=hashlib.sha256()
    allowed_reads=set(range(FRAME,FRAME+61))|{WORK+345}|set(range(0x20,0x60))|set(range(0x1000,4352))
    allowed_writes={FRAME+35,FRAME+36,WORK+345}|set(range(0x20,0x60))|set(range(0x1000,4352))
    def case(y,mode,viewport,old_viewport,high,old_high,label):
        nonlocal reused,clocks
        mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little')
        mem[FRAME-1:FRAME+62]=rng.randbytes(63);mem[WORK-1:WORK+449]=rng.randbytes(450)
        mem[FRAME+1]=viewport;mem[FRAME+38]=y
        mem[FRAME+36]=old_viewport;mem[FRAME+35]=old_high
        before=bytes(mem);want=bool(mode and y&7 and viewport==old_viewport and high==old_high)
        expected=bytearray(mem);expected[FRAME+36]=viewport;expected[FRAME+35]=high
        if want:expected[WORK+345]=y&7
        saved={r:rng.randrange(256) for r in (*range(2,18),28,29)}
        saved.update({6:WORK&255,7:WORK>>8,13:mode,24:high,28:FRAME&255,29:FRAME>>8});final={}
        _,cost,_,writes,reads=run(program,symbols['PO_NativeFightRows_ClassReuse'],mem,0,0,0,0,
            registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=1000)
        assert final[24]==want and final[1]==0,(y,mode,viewport,old_viewport,high,old_high,final[24])
        assert all(final[r]==saved[r] for r in (*range(2,18),28,29))
        assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little')
        assert set(reads)<=allowed_reads and set(writes)<=allowed_writes,(reads,writes)
        assert mem[FRAME-1:FRAME+62]==expected[FRAME-1:FRAME+62]
        assert mem[WORK-1:WORK+449]==expected[WORK-1:WORK+449]
        assert not any(at>=0x1000 for at in writes),'Leaf helper unexpectedly used stack'
        if not mode:assert WORK+345 not in reads and WORK+345 not in writes
        reused+=want;clocks+=cost;counts[label]=counts.get(label,0)+1
        digest.update(bytes((y,mode,viewport,old_viewport,high,old_high,want))+mem[FRAME-1:FRAME+62]+mem[WORK-1:WORK+449])
    for y in range(80,224):
        for mode in (0,1):
            for equal_view in (0,1):
                for equal_high in (0,1):case(y,mode,176,176 if equal_view else 177,1,equal_high,'all-Y-gates')
    for viewport in range(256):
        for fine in range(8):
            for mode in (0,1):
                for old_view in (viewport,viewport^1,viewport^128):
                    for old_high in (0,1):case(136+fine,mode,viewport,old_view,1,old_high,'viewport-fine-gates')
    for _ in range(4096):
        y=rng.randrange(80,224);mode=rng.randrange(2);viewport=rng.randrange(256);high=rng.randrange(2)
        case(y,mode,viewport,viewport if rng.randrange(2) else viewport^rng.randrange(1,256),
            high,high if rng.randrange(2) else high^1,'seeded-gates')
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,compiler=built['compiler'],
        seed=0x4699701,cases=sum(counts.values()),cases_by_kind=counts,reused=reused,
        actual_AVR_helper=True,exact_write_set=True,public_mode_never_touches_key=True,
        callee_saved_and_SP_preserved=True,additional_stack_bytes=0,total_clocks=clocks,
        result_sha256=digest.hexdigest(),source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS class reuse gates',result['cases'],'reused',reused,'digest',digest.hexdigest(),flush=True)

if __name__=='__main__':main()
