#!/usr/bin/env python3
"""Execute ASM dirty-mask helpers versus portable C, Python and captured masks."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import ctypes as C
import zlib
from avr_tools import tool
from pose_avr_test_cpu import load,run
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack,metadata
ROOT=Path(__file__).resolve().parents[1]
OLD,NEW,MASK=0x200,0x400,0x700
NAMES=('ConfigChanged','MarkOAM','MarkShadow','MarkView','MarkLatch')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--random-cases',type=int,default=1024);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(path));assert d['passed'],path
        for path,h in d['source_bindings'].items():bind(path,h)
        return d
    prior=report(ROOT/'build/native-motion-verification-v103.json');assert not prior['ship_eligible']
    stub=a.output/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n');bind(stub);bind(ROOT/'src/NativeRowMemo.h')
    targets=[]
    for label,source in (('C','NativeRowMemoDirtyReference.c'),('ASM','NativeRowMemoDirty.s')):
        source=ROOT/'src'/source;bind(source);obj=a.output/(label+'.o');elf=a.output/(label+'.elf');binary=a.output/(label+'.bin')
        flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-I'+str(a.output),'-I'+str(ROOT/'src')]
        subprocess.run([tool('avr-gcc'),*flags,*(['-x','assembler-with-cpp'] if source.suffix=='.s' else ['-std=gnu99']),'-c',str(source),'-o',str(obj)],check=True)
        roots='-Wl,--gc-sections,--relax,-e,PO_NativeRowMemo_ConfigChanged'+''.join(',-u,PO_NativeRowMemo_'+n for n in NAMES[1:])
        subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',roots,str(obj),'-lc','-lgcc','-o',str(elf)],check=True)
        subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
        bind(elf);flash=bind(binary).ljust(65536,b'\0');program,symbols=load(elf);targets.append((program,symbols,flash))
    seed=0x46910401;rng=random.Random(seed);digest=hashlib.sha256();counts=Counter();stacks=[[0]*5 for _ in range(2)];clocks=[[0]*5 for _ in range(2)]
    def check(kind,old=b'',new=b'',initial=bytes(18),height=8,view=(),label='synthetic',same_pointer=False):
        assert len(old)==len(new) and len(old)<=256 and len(initial)==18
        want=bytearray(initial);value=0
        def span(first,end):
            for y in range(max(80,first),min(224,end)):want[(y-80)>>3]|=1<<((y-80)&7)
        if kind=='ConfigChanged':value=int(any(old[i]!=new[i] for i in (0,1,2,3,6,7,8)))
        elif kind=='MarkOAM':
            if height not in (8,16):want[:]=b'\xff'*18
            else:
                for slot in range(64):
                    if old[slot*4:slot*4+4]!=new[slot*4:slot*4+4]:
                        span(old[slot*4]+1,old[slot*4]+1+height);span(new[slot*4]+1,new[slot*4]+1+height)
        elif kind=='MarkShadow':
            for i,(o,n) in enumerate(zip(old,new)):
                if o==n:continue
                if i<80:band=11+i//5
                elif i<85 or 197<=i<200:band=27
                elif i<95:continue
                elif i<197:band=17+(i-95)//17
                elif i<203:span(136,160);continue
                else:band=24
                span(band*8,(band+1)*8)
        elif kind=='MarkView':
            oy,ot,ob,ny,nt,nb=view
            def viewport(y,t,b,line):return t if line<y+2 else ((t&248)|(b&7)) if line==y+2 else b
            for y in range(80,224):
                if viewport(oy,ot,ob,y)!=viewport(ny,nt,nb,y):span(y,y+1)
        elif kind=='MarkLatch':
            for i in range(18):want[i]|=old[i]^new[i]
        else:raise AssertionError(kind)
        for index,(program,symbols,flash) in enumerate(targets):
            mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[OLD-1:OLD+len(old)+1]=b'\xa5'*(len(old)+2);mem[NEW-1:NEW+len(new)+1]=b'\xa5'*(len(new)+2);mem[MASK-1:MASK+19]=b'\xa5'*20
            mem[OLD:OLD+len(old)]=old;mem[NEW:NEW+len(new)]=new;mem[MASK:MASK+18]=initial
            new_at=OLD if same_pointer else NEW
            args={24:OLD&255,25:OLD>>8,22:new_at&255,23:new_at>>8}
            if kind=='MarkOAM':args.update({20:height,18:MASK&255,19:MASK>>8})
            elif kind in ('MarkShadow','MarkLatch'):args.update({20:MASK&255,21:MASK>>8})
            elif kind=='MarkView':args=dict(zip((24,22,20,18,16,14),view));args.update({12:MASK&255,13:MASK>>8})
            saved={r:rng.randrange(256) for r in (*range(2,18),28,29)};saved.update(args);final={}
            _,cost,_,writes,reads=run(program,symbols['PO_NativeRowMemo_'+kind],mem,0,0,0,0,registers=saved,registers_out=final,flash=flash,hardware_stack=True,max_steps=500000)
            assert final[1]==0 and all(final[r]==saved[r] for r in (*range(2,18),28,29)),(kind,label,'ABI')
            assert mem[0x5d:0x5f]==(4351).to_bytes(2,'little') and mem[MASK-1]==mem[MASK+18]==165
            assert mem[OLD-1:OLD+len(old)+1]==b'\xa5'+old+b'\xa5' and mem[NEW-1:NEW+len(new)+1]==b'\xa5'+new+b'\xa5',(kind,label,'input mutation')
            assert mem[MASK:MASK+18]==want,(kind,label,index,old.hex(),new.hex(),height,view,mem[MASK:MASK+18].hex(),want.hex())
            if kind=='ConfigChanged':assert final[24]==value
            allowed=set(range(0x20,0x60))|set(range(0xf00,4352))|set(range(OLD,OLD+len(old)))|set(range(NEW,NEW+len(new)))|set(range(MASK,MASK+18))
            assert set(reads)<=allowed and set(writes)<=set(range(0x20,0x60))|set(range(0xf00,4352))|set(range(MASK,MASK+18)),(kind,label,'bounds')
            use=[at for at in writes if at>=0xf00];slot=NAMES.index(kind);stacks[index][slot]=max(stacks[index][slot],4352-min(use) if use else 0);clocks[index][slot]+=cost
        counts[label+':'+kind]+=1;digest.update(kind.encode()+old+new+initial+bytes((height,value))+bytes(view)+want)
        return bytes(want),value
    for height in (8,16):
        for y in range(256):
            for field in range(4):
                old=bytearray((255,)*256);old[4]=y;new=bytearray(old);new[4+field]^=1
                check('MarkOAM',bytes(old),bytes(new),height=height,label='all-Y/slot-fields')
    for i in range(211):
        old=bytes(211);new=bytearray(old);new[i]=255;check('MarkShadow',old,bytes(new),label='all-shadow-indices')
    for y in range(256):
        check('MarkView',view=(y,177,176,255-y,177,176),label='all-splits')
        check('MarkView',view=(y,248,7,y,255,0),label='mixed-fine-splits')
    for i in range(144):
        old=bytes(18);new=bytearray(old);new[i>>3]=1<<(i&7);check('MarkLatch',old,bytes(new),label='all-latch-bits')
    for _ in range(a.random_cases):
        initial=bytes(rng.randrange(256) for _ in range(18))
        for kind,size in (('ConfigChanged',9),('MarkOAM',256),('MarkShadow',211),('MarkLatch',18)):
            old=bytes(rng.randrange(256) for _ in range(size));new=bytearray(old)
            for _ in range(rng.randrange(9)):new[rng.randrange(size)]^=rng.randrange(1,256)
            check(kind,old,bytes(new),initial,height=rng.choice((0,1,7,8,16,17,255)),label='seeded')
        check('MarkView',initial=initial,view=tuple(rng.randrange(256) for _ in range(6)),label='seeded')
    print('PASS synthetic dirty helpers',sum(counts.values()),flush=True)
    capture=report(ROOT/'build/native-roster-display-v54/validation.json');positions=shadow_addresses();host_path=ROOT/'build/native-referee-fight-rows-host-v76/fight.so';bind(host_path)
    lib=C.CDLL(str(host_path));ptr=C.POINTER(C.c_ubyte);lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte;lib.line.argtypes=[ptr,*([C.c_ubyte]*4)];lib.line.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    seen={};transitions=0;unique_pairs=0
    for case in capture['cases']:
        match=case['match'];tag=f"m{match:02}-{case['profile']}";path=ROOT/'build/native-roster-display-v54'/case['snapshot_file'];bind(path,case['sha256']);snaps=unpack(path);image=array(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin'))
        expected=zlib.decompress(bind(ROOT/'build/native-row-invalidation-v103'/(tag+'.mask.z')));state=[]
        for snap in snaps:
            m=metadata(snap);oam=snap[2048:2304];shadow=bytes(snap[at-8192] for at in positions);height=16 if m['control']&32 else 8
            assert lib.start(image,match,array(shadow));buffer=array(oam)
            values=[lib.line(buffer,y,height,m['top_scroll'],m['bottom_scroll']) for y in range(80,224)];assert all(v<2 for v in values)
            latch=bytes(sum(values[i*8+b]<<b for b in range(8)) for i in range(18));cfg=bytes((match,height,m['low_fe'],m['high_fe'],m['top_scroll'],m['bottom_scroll'],0,0,0));state.append((oam,shadow,cfg,latch))
        for number,(previous,current) in enumerate(zip(case['fields'],case['fields'][1:])):
            old_oam,old_shadow,old_cfg,old_latch=state[previous];oam,shadow,cfg,latch=state[current];want=expected[number*18:number*18+18]
            key=b''.join((old_oam,oam,old_shadow,shadow,old_cfg,cfg,old_latch,latch));transitions+=1
            if key in seen:assert seen[key]==want;continue
            unique_pairs+=1;mask=bytes(18)
            if old_cfg!=cfg:
                _,changed=check('ConfigChanged',old_cfg,cfg,label='captured')
            else:changed=0
            if changed:mask=b'\xff'*18
            else:
                if old_oam!=oam:mask,_=check('MarkOAM',old_oam,oam,mask,height=cfg[1],label='captured')
                if old_shadow!=shadow:mask,_=check('MarkShadow',old_shadow,shadow,mask,label='captured')
                view=(old_oam[0],old_cfg[4],old_cfg[5],oam[0],cfg[4],cfg[5])
                if view[:3]!=view[3:]:mask,_=check('MarkView',initial=mask,view=view,label='captured')
                if old_latch!=latch:mask,_=check('MarkLatch',old_latch,latch,mask,label='captured')
            assert mask==want,(tag,number,mask.hex(),want.hex());seen[key]=mask
        print('PASS captured dirty masks',tag,'transitions',transitions,'unique',unique_pairs,flush=True)
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/avr_tools.py',ROOT/'tools/build_native_tile_storage.py',ROOT/'tools/capture_native_display.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,production_row_cache_implemented=False,actual_AVR_C_and_ASM=True,seed=seed,
        cases=sum(counts.values()),cases_by_kind=dict(counts),captured_transitions=transitions,unique_captured_pairs=unique_pairs,
        original_ROM_captured_inputs=True,fresh_ROM_execution=False,source_lifetime_and_transaction_proved=False,
        ABI_SP_r1_memory_and_readonly_inputs=True,helpers=NAMES,maximum_stack_bytes_C_ASM=stacks,total_clocks_C_ASM=clocks,
        result_sha256=digest.hexdigest(),source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS ASM dirty helpers',result['cases'],'captured',transitions,'digest',digest.hexdigest(),flush=True)

if __name__=='__main__':main()
