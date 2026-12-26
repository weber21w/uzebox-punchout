#!/usr/bin/env python3
"""Substitute native $C890 memory effects during persistent ROM fight replays.

All other stages execute original ROM code and relay their individual writes.
Neither native working RAM nor OAM is resynchronized between calls. The test
compares before any subsequent external write can hide a first difference.
This is $C890-only co-simulation, not full native gameplay or AVR timing.
"""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from avr_tools import host_compiler
from extract_chr_graphics import read_ines
import nes_fight_reference as reference
from fuzz_fight_states import inputs, entry_for

ROOT=Path(__file__).resolve().parents[1]
ParentMemory=reference.FightMemory


class ShadowMemory(ParentMemory):
    def __init__(self):
        self.shadow=None
        self.inside_oam=False
        super().__init__()

    def __setitem__(self,key,value):
        if self.shadow is not None and not self.inside_oam:
            if isinstance(key,int) and 0<=key<2048:
                self.shadow.external_write(key,value&255)
            elif isinstance(key,slice) and (key.start or 0)<2048:
                # Setup slices are allowed only before arming the substitute.
                raise AssertionError('Unexpected bulk RAM replacement during replay')
        super().__setitem__(key,value)


class Shadow:
    def __init__(self,lib,initial,packed=False):
        self.lib=lib
        self.packed=packed
        physical=bytearray(816 if packed else 2048)
        for address,value in enumerate(initial):
            index=self.index(address)
            if index is not None:physical[index]=value
        self.ram=(C.c_ubyte*(len(physical)+2)).from_buffer_copy(b'\xa5'+physical+b'\xa5')
        self.oam=(C.c_ubyte*258).from_buffer_copy(b'\xa5'+initial[512:768]+b'\xa5')
        self.external_writes=0
        self.unretained_external_writes=0

    def index(self,address):
        if not self.packed:return address
        if address==0x410:return 0x62
        if address<0x100:return address
        if 0x300<=address<0x400:return address-0x200
        if 0x4d0<=address<0x600:return address-0x2d0
        return None

    def external_write(self,address,value):
        if 512<=address<768:
            self.oam[1+address-512]=value
        else:
            index=self.index(address)
            if index is not None:self.ram[1+index]=value
            else:self.unretained_external_writes+=1
        self.external_writes+=1

    def image(self):
        value=bytearray(self.ram[1+self.index(address)] if self.index(address) is not None else 0 for address in range(2048))
        value[512:768]=bytes(self.oam[1:257])
        return bytes(value)

    def check(self,want,tag):
        got=self.image()
        # Native C does not reproduce dead 6502 hardware return-stack bytes.
        differences=[(hex(i),a,b) for i,(a,b) in enumerate(zip(got,want)) if a!=b and not 256<=i<512
                     and (not self.packed or 512<=i<768 or (self.index(i) is not None and i!=0x62))]
        assert not differences,(tag,differences[:16])
        assert self.ram[0]==self.ram[len(self.ram)-1]==self.oam[0]==self.oam[257]==165

    def update(self):
        return self.lib.start(C.byref(self.ram,1),C.byref(self.oam,1))


def build(out,packed=False):
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;\n')
    shim=out/'oam.c'
    shim.write_text('''#include "PunchOutNativeOAM.h"
u8 rom[131072];u32 reads;
static u8 provider(void *context,u8 bank,u16 address){
 (void)context;++reads;
 return rom[address>=0xa000?(u32)13*8192+address-0xa000:(u32)(bank&15)*8192+address-0x8000];
}
u8 start(u8 *ram,u8 *oam){return PO_NativeOAM_Update(ram,2048,oam,0,provider);}
''')
    subprocess.run([host_compiler(),'-O2','-fPIC','-shared','-DPO_ROM_MAC_MOTION=1',
                    '-DPO_NATIVE_OAM_PACKED='+str(int(packed)),'-I'+str(out),'-I'+str(ROOT/'src'),
                    str(ROOT/'src/PunchOutNativeOAM.c'),str(shim),'-o',str(out/'oam.so')],check=True)
    lib=C.CDLL(str(out/'oam.so'))
    lib.start.argtypes=[C.c_void_p,C.c_void_p]
    lib.start.restype=C.c_ubyte
    (C.c_ubyte*131072).in_dll(lib,'rom')[:]=read_ines(ROOT/'assets/punchout.nes').prg
    return lib


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--matches',nargs='+',type=int,default=list(range(14)))
    p.add_argument('--frames',type=int,default=256)
    p.add_argument('--profiles',nargs='+',default=['defense','pressure'])
    p.add_argument('--seed',type=lambda x:int(x,0),default=0x4694900)
    p.add_argument('--packed-ram',action='store_true')
    a=p.parse_args()
    out=a.output.resolve()
    out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes()
        bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest()
        return raw
    for path in (Path(__file__),ROOT/'src/PunchOutNativeOAM.c',ROOT/'src/PunchOutNativeOAM.h',
                 ROOT/'src/PunchOutNativeOAM.inc',ROOT/'src/PunchOutNativeContact.h',
                 ROOT/'tools/generate_native_oam.py',ROOT/'tools/nes_fight_reference.py',
                 ROOT/'tools/screen_capture.py',ROOT/'tools/mini6502.py',
                 ROOT/'tools/fuzz_fight_states.py',ROOT/'assets/punchout.nes'):
        bind(path)
    if a.packed_ram:bind(ROOT/'src/PlayableStorage.h')
    lib=build(out,a.packed_ram)
    reference.FightMemory=ShadowMemory
    reads=C.c_uint32.in_dll(lib,'reads')
    cases=[]
    fixtures=bytearray()
    fixture_index=[]
    flags=Counter()
    for match in a.matches:
        for profile_index,profile in enumerate(a.profiles):
            seed=a.seed+match*32+profile_index
            entry=entry_for(match,'fresh')
            buttons=inputs(profile,seed,a.frames)
            n=reference.NesFight(match,entry,invincible=False)
            shadow=Shadow(lib,entry,a.packed_ram)
            n.m.shadow=shadow
            old_step=n.cpu.step
            active=None
            calls=changed=0
            def step():
                nonlocal active,calls,changed
                c=n.cpu
                if c.pc==0xc890:
                    assert active is None
                    before=bytes(n.m[:2048])
                    shadow.check(before,('before',match,profile,n.m.frame))
                    sp=c.sp
                    return_pc=(n.m[0x100+((sp+1)&255)]|(n.m[0x100+((sp+2)&255)]<<8))+1
                    active=(before,return_pc&65535,(sp+2)&255,n.m.frame)
                    n.m.inside_oam=True
                    status=shadow.update()
                    assert status==0,('Native status',status,match,profile,n.m.frame,before[0xa0:0xac].hex())
                result=old_step()
                if active is not None and c.pc==active[1] and c.sp==active[2]:
                    before,_,_,field=active
                    after=bytes(n.m[:2048])
                    shadow.check(after,('after',match,profile,field))
                    calls+=1
                    flags[before[0xa0]]+=1
                    if before[0xa0] or calls==1:
                        offset=len(fixtures)
                        fixtures.extend(before+after)
                        fixture_index.append(dict(match=match,profile=profile,field=field,offset=offset,
                            flags=before[0xa0],selector=before[0xa1],bank=before[2]))
                    changed+=int(before[512:768]!=after[512:768])
                    n.m.inside_oam=False
                    active=None
                return result
            n.cpu.step=step
            completed=0
            for button in buttons:
                try:
                    state=n.frame(button)
                except RuntimeError as error:
                    if 'No completed fight update' not in str(error):
                        raise
                    break
                completed+=1
                if state[0] in (0x40,0xfd,0xfe):
                    break
            assert active is None and calls>0
            item=dict(match=match,profile=profile,seed=seed,completed_fight_updates=completed,
                      native_C890_calls=calls,OAM_changing_calls=changed,external_scalar_writes=shadow.external_writes,
                      unretained_external_writes=shadow.unretained_external_writes)
            cases.append(item)
            print('PASS',item,flush=True)
    (out/'fixtures.bin').write_bytes(fixtures)
    (out/'fixtures.json').write_text(json.dumps(fixture_index,indent=2)+'\n')
    for path in (out/'fixtures.bin',out/'fixtures.json',out/'uzebox.h',out/'oam.c',out/'oam.so'):
        bind(path)
    for path,digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        original_ROM_executed=True,C890_only_cosimulation=True,persistent_native_RAM_and_OAM=True,
        mid_bout_resynchronization=False,other_ROM_stages_relay_individual_writes=True,
        hardware_6502_stack_page_compared=False,AVR_timing_verified=False,
        packed_RAM=a.packed_ram,physical_RAM_bytes=816 if a.packed_ram else 2048,
        original_0x62_alias_excluded=a.packed_ram,
        native_C890_calls=sum(c['native_C890_calls'] for c in cases),
        completed_fight_updates=sum(c['completed_fight_updates'] for c in cases),
        ROM_data_reads=reads.value,flag_counts=dict(flags),fixtures=len(fixture_index),
        cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',report['native_C890_calls'],'persistent calls;',len(fixture_index),'fixtures',flush=True)


if __name__=='__main__':
    main()
