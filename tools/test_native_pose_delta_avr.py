#!/usr/bin/env python3
"""Check native parent-pose decoding on AVR with real SPI and original art."""
import argparse
import hashlib
import json
import random
import struct
import subprocess
from collections import Counter
from pathlib import Path
from avr_tools import tool
from pose_avr_test_cpu import load,run
from test_triplet_video import Bus
from native_pose_delta import restore
from native_pose_forest import restore as restore_forest
from native_pose_patch import patch as make_patch
from pose_codec import pack
from probe_128k_round_buffers import resource
from probe_128k_handoff_prep import pose_pixels

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    manifest=json.loads(bind(a.layouts/'validation.json'));assert manifest['passed'] and manifest['pose_deltas']
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    storage=out/'storage.S';storage.write_text('''.section .bss
.global po_lines,po_ring_lookup,po_epoch
po_lines: .skip 448
po_ring_lookup: .skip 320
po_epoch: .skip 1
''')
    flags=['-mmcu=atmega644','-Os','-ffunction-sections','-fdata-sections','-fstack-usage','-I'+str(out),'-I'+str(ROOT/'kernel')]
    objects=[]
    for source in (ROOT/'src/TripletPose.c',ROOT/'kernel/spiram.s',storage):
        obj=out/(source.stem+'.o');extra=['-x','assembler-with-cpp'] if source.suffix in ('.S','.s') else []
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(source),'-o',str(obj)],check=True);objects.append(obj)
    elf=out/'pose.elf'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib',
        '-Wl,--relax,--gc-sections,-u,PO_TripletNativePose,-e,PO_TripletNativePose',*map(str,objects),'-lgcc','-o',str(elf)],check=True)
    binary=out/'pose.bin';subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    flash=binary.read_bytes().ljust(65536,b'\0')
    program,symbols=load(elf);rng=random.Random(0xD038469)
    def addr(name):return symbols[name]&65535
    scratch=addr('po_lines');workspace=addr('po_ring_lookup');epoch_at=addr('po_epoch')
    cartridge=bind(ROOT/'default/PUNCHOUT.UZE');cases=rows=pixels=0;clocks=[];worst=None;by_match=[]
    for path in (Path(__file__),ROOT/'src/TripletPose.c',ROOT/'src/TripletNativePose.h',ROOT/'tools/native_pose_delta.py',ROOT/'tools/native_pose_forest.py',ROOT/'tools/native_pose_patch.py',ROOT/'tools/pose_codec.py',ROOT/'tools/pose_avr_test_cpu.py'):bind(path)

    def exercise(image,base,pose,height,expected,*,interrupt_read=None,expect_valid=True):
        mem=bytearray(rng.randbytes(65536));mem[epoch_at]=77;mem[0x22]=0xB5;mem[0x5D]=0xFF;mem[0x5E]=0x10
        before=bytes(mem);bus=Bus(image,mem);transactions=0;injected=False
        def write(at,value,cycle):
            nonlocal transactions
            if at==0x22 and not(value&16) and bus.port&16:transactions+=1
            bus.write(at,value,cycle)
        def read(at,cycle):
            nonlocal injected
            value=bus.read(at,cycle)
            if at==0x4E and transactions==interrupt_read and not injected:
                injected=True;mem[epoch_at]=78;mem[scratch:scratch+448]=bytes([40])*448
                return value^128
            return value
        regs={i:v for i,v in zip((22,23,24,25),base.to_bytes(4,'little'))}
        regs.update({20:pose,18:height,16:77})
        result,cycles,_,writes,_=run(program,symbols['PO_TripletNativePose'],mem,0,77,scratch,epoch_at,
            registers=regs,io_read=read,io_write=write,flash=flash,max_steps=400000,hardware_stack=True)
        allowed=set(range(scratch,scratch+(448 if injected else height*3)))|set(range(workspace,workspace+64))|set(range(workspace+288,workspace+306))|{epoch_at}|set(range(0x20,0x60))|set(range(0x1040,0x1100))
        assert all(at in allowed for at in writes),('Write escaped scratch',pose,sorted(set(writes)-allowed))
        assert not bus.writes
        if interrupt_read is None:
            if expect_valid:assert result==1 and mem[scratch:scratch+height*3]==expected,(pose,'native descriptor commands')
            else:assert result==0,(pose,'accepted malformed descriptor')
        else:assert injected and result==0,(pose,'interrupt',interrupt_read,injected,result)
        return cycles,transactions,bytes(mem[scratch:scratch+height*3])

    for match in range(14):
        image=bytearray(bind(a.layouts/f'fight-{match:02}.bin'))
        assert hashlib.sha256(image).hexdigest()==manifest['cases'][match]['sha256']
        fight=resource(cartridge,match);count,height=struct.unpack_from('<HB',image,32768+10);base=struct.unpack_from('<I',image,32768+32)[0]
        programs=[]
        for pose in range(count):
            off,token=struct.unpack_from('<HH',image,32768+320+pose*4);parent=token>>9
            programs.append(dict(parent=parent-1 if parent else None,program=bytes(image[base+off:base+off+(token&511)])))
        expected=(restore_forest if manifest.get('pose_forest') else restore)(programs,height);order=list(range(count));rng.shuffle(order)
        match_cycles=[]
        for pose in order:
            cycles,transactions,commands=exercise(image,base,pose,height,expected[pose])
            body=pose_pixels(fight,pose);tables=image[31744:32512]
            for y in range(height):
                lo,hi,flags=commands[y*3:y*3+3];physical=lo|(hi<<8)|((flags&128)<<9);x=flags&127
                record=image[physical:physical+22]
                restored=bytes(tables[c*256+code] for code in record[:21] for c in range(3))+bytes([record[21]^fight[48]])
                rgb=bytes(fight[48+v] for b in body[y*32:y*32+32] for v in (b>>4,b&15));origin=body[height*32+y]
                canvas=bytearray([fight[48]])*192;reference=bytearray(canvas)
                canvas[x:x+64]=restored;reference[origin:origin+64]=rgb
                assert canvas==reference,(match,pose,y,'original port graphics')
            cases+=1;rows+=height;pixels+=height*64;clocks.append(cycles);match_cycles.append(cycles)
            if worst is None or cycles>worst[0]:worst=(cycles,image,base,pose,height,expected[pose],transactions)
        by_match.append(dict(match=match,poses=count,maximum_cycles=max(match_cycles)))
        print('PASS native parent descriptors',match,count,'poses; max',max(match_cycles),'clocks',flush=True)
    _,image,base,pose,height,expected,transactions=worst
    for index in range(1,transactions+1):exercise(image,base,pose,height,expected,interrupt_read=index)
    # Exercise each patch opcode independently of atlas coverage. Repeated
    # source rows keep full root LZ streams within the448-byte ABI at height149.
    fuzz_cases=512;fuzz_clocks=[];modes=Counter()
    for trial in range(fuzz_cases):
        h=(1,2,8,64,148,149)[trial%6];seed=rng.randbytes(min(h,16)*3)
        parent=(seed*((h*3+len(seed)-1)//len(seed)))[:h*3];target=bytearray(parent)
        for _ in range(rng.randrange(1,5)):
            channel=rng.randrange(3);start=rng.randrange(h);end=rng.randrange(start+1,h+1);delta=rng.randrange(1,256)
            for row in range(start,end):target[row*3+channel]=(target[row*3+channel]+delta)&255
        for _ in range(rng.randrange(12)):target[rng.randrange(h*3)]=rng.randrange(256)
        root=bytearray()
        for channel in range(3):
            plane=parent[channel::3];root+=pack(bytes((v-(plane[i-1] if i else 0))&255 for i,v in enumerate(plane)))
        patch_program=make_patch(parent,target)
        assert len(root)<=448 and len(patch_program)<=448
        at=0
        while True:
            word,n=struct.unpack_from('<HB',patch_program,at);at+=3
            if word==65535:break
            mode=word>>9;modes[mode]+=1;at+=1 if mode&1 else n
        synthetic=bytearray(131072);b=16384;synthetic[b:b+len(root)]=root;synthetic[b+len(root):b+len(root)+len(patch_program)]=patch_program
        # Alternate logical order to force forward parent IDs as well.
        child=trial&1;ancestor=child^1
        struct.pack_into('<HH',synthetic,33088+ancestor*4,0,len(root))
        struct.pack_into('<HH',synthetic,33088+child*4,len(root),len(patch_program)|((ancestor+1)<<9))
        fuzz_cycles,_,_=exercise(synthetic,b,child,h,bytes(target));fuzz_clocks.append(fuzz_cycles)
    # Force contiguous-add mode1, including byte wraparound.
    h=10;parent=bytes(range(h*3));root=bytearray()
    for channel in range(3):
        plane=parent[channel::3];root+=pack(bytes((v-(plane[i-1] if i else 0))&255 for i,v in enumerate(plane)))
    patch_program=struct.pack('<HB',0x200|4,7)+b'\xff\xff\xff\0';target=bytearray(parent)
    for i in range(4,11):target[i]=(target[i]-1)&255
    synthetic=bytearray(131072);b=16384;synthetic[b:b+len(root)]=root
    struct.pack_into('<HH',synthetic,33088,0,len(root));struct.pack_into('<HH',synthetic,33092,len(root),len(patch_program)|(1<<9))
    synthetic[b+len(root):b+len(root)+len(patch_program)]=patch_program;exercise(synthetic,b,1,h,bytes(target));modes[1]+=1
    malformed=[b'',b'\xff\xff\1',b'\xff\xff\0x',struct.pack('<HB',0x800,1)+b'\0',
        struct.pack('<HB',0x600|29,2)+b'\1',struct.pack('<HB',0,0),struct.pack('<HB',0x400,2)+b'\1']
    invalid_cases=0
    for patch_program in malformed:
        struct.pack_into('<HH',synthetic,33092,len(root),len(patch_program)|(1<<9))
        synthetic[b+len(root):b+len(root)+len(patch_program)]=patch_program;exercise(synthetic,b,1,h,b'',expect_valid=False);invalid_cases+=1
    for parents in ((1,), (2,1), (2,3,4,5,0), (49,)):
        for index,parent_id in enumerate(parents):struct.pack_into('<HH',synthetic,33088+index*4,0,len(root)|(parent_id<<9))
        exercise(synthetic,b,0,h,b'',expect_valid=False);invalid_cases+=1
    assert {0,1,2,3}<=modes.keys(),modes
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        real_spi_assembly=True,random_pose_order=True,poses=cases,rows=rows,pixels=pixels,
        physical_avr_stack=True,
        synthetic_patch_cases=fuzz_cases+1,synthetic_patch_modes=dict(modes),malformed_patch_or_parent_cases=invalid_cases,
        maximum_synthetic_decode_clocks_with_spi=max(fuzz_clocks),
        exact_original_port_pixels=True,exact_descriptor_commands=True,caller_abi_preserved=True,
        scratch_write_guards=True,interrupt_transactions_rejected=transactions,
        maximum_decode_clocks_with_spi=max(clocks),minimum_decode_clocks_with_spi=min(clocks),
        new_static_sram_bytes=0,borrowed_compositor_state_bytes=18,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        whole_bout_pacing_verified=False,cases_by_match=by_match,source_bindings=bindings,
        elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest())
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','cases_by_match')},indent=2))


if __name__=='__main__':main()
