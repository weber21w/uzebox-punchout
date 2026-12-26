#!/usr/bin/env python3
"""Compare the C persistent tile writer to executed bank-11 ROM commands.

Exercises all 145 Mac/referee descriptors on arbitrary retained nametables,
then seeded command histories and every field of supplied gameplay captures.
This proves ordered tile writes and display latching, not the final raster or
its runtime dispatch/packing. The production cartridge is never overwritten.
"""
import argparse
import ctypes as C
import hashlib
import json
import random
import subprocess
from pathlib import Path

from avr_tools import host_compiler, tool
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import call_dispatch_routine
from extract_presentation_backgrounds import make_memory
from test_live_fight_graphics_bridge import write_stubs

ROOT=Path(__file__).resolve().parents[1]
POSES=tuple(range(98))+tuple(range(0x80,0xAF))
FIELDS=(0x60,0x63,0x64,0x66,0x67,0x69,0xE0,0xE1)

WRAPPER=r'''
#include "PunchOutNativeTiles.h"
#include "PunchOutNativeFight.h"
typedef struct {u8 *source,*ppu,*events;u16 count;} Sink;
static Sink sink;
u8 PO_NativeTiles_Read(u16 address){return sink.source[address];}
void PO_NativeTiles_Write(u16 address,u8 tile){
    Sink *s=&sink;u16 at=s->count++*3;
    s->events[at]=address;s->events[at+1]=address>>8;s->events[at+2]=tile;
    s->ppu[address]=tile;
}
__attribute__((visibility("default")))
u8 test_run(u8 *ram,u8 *source,u8 *ppu,u8 *events,u16 *count,u8 resolve){
    sink=(Sink){source,ppu,events,0};
    u8 result=resolve?PO_NativeFight_MacPose(ram,2048):0;
    if(!result)result=PO_NativeTiles_Consume(ram,2048);
    *count=sink.count;return result;
}
'''


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--seed',type=lambda v:int(v,0),default=0x80208280)
    p.add_argument('--fuzz-commands',type=int,default=8192)
    p.add_argument('--contexts',type=Path,nargs='*',default=[])
    p.add_argument('--packed',type=Path,help='Drive captured display updates from this verified native-core replay build')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    report_path=out/'validation.json'
    report_path.write_text(json.dumps(dict(passed=False,status='incomplete'))+'\n')
    rom=read_ines(ROOT/'assets/punchout.nes');rng=random.Random(a.seed)
    bindings={}
    def bind(path):
        path=path.resolve();raw=path.read_bytes();bindings[str(path)]=hashlib.sha256(raw).hexdigest();return raw
    for path in (ROOT/'assets/punchout.nes',ROOT/'src/PunchOutNativeTiles.c',
                 ROOT/'src/PunchOutNativeTiles.h',ROOT/'src/PunchOutNativeFight.c',
                 ROOT/'src/PunchOutMacPoseData.h',Path(__file__)):
        bind(path)
    host_include=out/'host-include'
    if not host_include.exists():write_stubs(host_include)
    wrapper=out/'wrapper.c';wrapper.write_text(WRAPPER)
    library=out/'tiles.so'
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared',
        '-ffunction-sections','-fdata-sections','-fvisibility=hidden','-Wl,--gc-sections',
        '-I'+str(host_include),'-I'+str(ROOT/'src'),str(wrapper),
        str(ROOT/'src/PunchOutNativeTiles.c'),str(ROOT/'src/PunchOutNativeFight.c'),
        '-o',str(library)],check=True)
    lib=C.CDLL(str(library));run=lib.test_run
    ptr=C.POINTER(C.c_ubyte)
    run.argtypes=[ptr,ptr,ptr,ptr,C.POINTER(C.c_uint16),C.c_ubyte];run.restype=C.c_ubyte
    memory=make_memory(rom.prg);memory[0x8000:0xA000]=rom.prg[11*8192:12*8192]
    source=(C.c_ubyte*65536).from_buffer_copy(memory)
    ram=(C.c_ubyte*2048)();ppu=(C.c_ubyte*16384)();events=(C.c_ubyte*12288)();count=C.c_uint16()
    total=written=checked_bytes=0;read_addresses=set();footprints={};max_writes=0
    transitions=[]

    def compare(label,resolve=True):
        nonlocal total,written,checked_bytes,max_writes
        # Both sides start with the same full RAM and arbitrary retained art.
        ram[:]=bytes(memory[:2048]);ppu[:]=memory.ppu
        pending=bool(memory[0x60]) and not(memory[0x60]&128)
        memory.writes=[]
        if resolve:
            call_dispatch_routine(memory,0x8280)
            pending=bool(memory[0x60]) and not(memory[0x60]&128)
        if pending:call_dispatch_routine(memory,0x8020)
        result=run(ram,source,ppu,events,C.byref(count),resolve)
        assert result==0,(label,'C status',result)
        actual=[(events[i*3]|(events[i*3+1]<<8),events[i*3+2]) for i in range(count.value)]
        expected=[(addr,value) for _,addr,value in memory.writes]
        assert actual==expected,(label,'ordered writes',actual,expected)
        assert bytes(ppu)==memory.ppu,(label,'persistent PPU')
        assert all(ram[x]==memory[x] for x in FIELDS),(label,'RAM',[(hex(x),ram[x],memory[x]) for x in FIELDS if ram[x]!=memory[x]])
        total+=1;written+=len(actual);checked_bytes+=len(ppu);max_writes=max(max_writes,len(actual))
        return actual

    # All descriptors, both PPU increments, deliberately retained unrelated art.
    for increment in (0,4):
        for pose in POSES:
            memory.ppu[:]=rng.randbytes(16384)
            memory[0x10]=0x10|increment;memory[0x60]=0x80;memory[0x61]=pose
            memory.ppu_address_high=True
            actual=compare(('descriptor',increment,pose))
            if increment==4:footprints[pose]=actual
    # Arbitrary pending flags: unresolved requests cannot draw early, idle
    # requests cannot replay the previous command, positive requests consume.
    for flag in range(256):
        memory[0x10]=0x14;memory[0x60]=0x80;memory[0x61]=0
        call_dispatch_routine(memory,0x8280)
        memory[0x60]=flag;memory.ppu_address_high=True
        compare(('pending',flag),resolve=False)
    # Persistent histories, including referee/Mac interleaving and CHR banks.
    memory.ppu[:]=rng.randbytes(16384)
    for step in range(a.fuzz_commands):
        pose=rng.choice(POSES)
        memory[0x10]=0x14;memory[0x60]=0x80;memory[0x61]=pose
        memory.ppu_address_high=True
        compare(('fuzz',step,pose));transitions.append(pose)

    shadow_addresses=sorted({addr for writes in footprints.values() for addr,value in writes})
    capture_fields=consumed=0;capture_reports=[]
    for path in a.contexts:
        path=(path/'contexts.json' if path.is_dir() else path).resolve()
        data=json.loads(bind(path));assert data['all_fields_captured']
        native=None
        if a.packed:
            case_path=Path(data['source_case']);case=json.loads(bind(case_path))
            entry_path=case_path.parent/case['entry_file'];entry=bind(entry_path)
            buttons=bind(case_path.parent/case['input_file'])[:len(data['fields'])]
            assert hashlib.sha256(entry).hexdigest()==case['entry_sha256']
            executable=a.packed/('invincible.exe' if case['invincible'] else 'mortal.exe')
            bind(executable);bind(a.packed/'build.json')
            native=subprocess.check_output([str(executable.resolve()),str(case['match']),str(entry_path),'context'],input=buttons)
            assert len(native)==2055*len(data['fields'])
        initial=data['initial'];previous=bind(path.parent/initial['ppu_file'])
        assert hashlib.sha256(previous).hexdigest()==initial['ppu_sha256']
        bank=initial['bank'];fields=0;retained=previous
        for field in data['fields']:
            c=data['contexts'][field['context_index']]
            expected=bind(path.parent/c['ppu_file'])
            assert hashlib.sha256(expected).hexdigest()==c['ppu_sha256']
            memory.ppu[:]=bytes(0x2000)+retained+bytes(0x1800)
            memory[0x10]=0x14;memory[0x69]=bank
            display=native[fields*2055+2048:(fields+1)*2055] if native is not None else None
            if display is not None:
                assert (display[0],display[1],display[2],display[5],display[6])==(c['pose'],int(field['patch_consumed']),field['display_scroll'],c['getup'],c['referee']),(path,field['update'],'native display latch',list(display))
            memory[0x60]=0x80 if (display[1] if display is not None else field['patch_consumed']) else 0
            memory[0x61]=display[0] if display is not None else c['pose'];memory.ppu_address_high=True
            actual=compare(('capture',str(path),field['update']))
            if not field['patch_consumed']:assert not actual
            # Deduplicated contexts can first appear on a field with no patch;
            # their recorded mac_writes are not a per-field write trace. Check
            # the entire persistent tile shadow instead, including idle fields.
            assert memory[0x69]&31==c['bank'],(path,field['update'],'CHR bank')
            for addr in shadow_addresses:
                if 0x2000<=addr<0x2800:
                    assert memory.ppu[addr]==expected[addr-0x2000],(path,field['update'],hex(addr),memory.ppu[addr],expected[addr-0x2000])
            retained=bytes(memory.ppu[0x2000:0x2800]);bank=c['bank'];fields+=1
            consumed+=bool(field['patch_consumed'])
        capture_fields+=fields;capture_reports.append(dict(source=str(path),fields=fields))

    # Compile the original byte span needed by every legal descriptor. Parsing
    # accounts for literal FD tiles and FE run operands, not just byte search.
    for pose in POSES:
        base=make_memory(rom.prg);base[0x8000:0xA000]=rom.prg[11*8192:12*8192]
        base[0x60]=0x80;base[0x61]=pose;call_dispatch_routine(base,0x8280)
        start=base[0x66]|base[0x67]<<8
        # Every byte through the FD bank operand is read in order. Zero is
        # both delimiter and an empty-column control; parse that grammar.
        at=start;control=False
        for _ in range(256):
            v=base[at];read_addresses.add(at);at+=1
            if control:
                control=False
                if v==0xFD:
                    read_addresses.add(at);break
                if v==0xFE:
                    read_addresses.update((at,at+1));at+=2;continue
            if not v:control=True
        else:raise AssertionError(('unterminated stream',pose))
    first=min(read_addresses);last=max(read_addresses)
    stream=rom.prg[11*8192+first-0x8000:11*8192+last-0x8000+1]
    (out/'streams.bin').write_bytes(stream)
    (out/'footprints.json').write_text(json.dumps({str(k):v for k,v in footprints.items()})+'\n')
    (out/'shadow-addresses.json').write_text(json.dumps(shadow_addresses)+'\n')
    (out/'fuzz-commands.bin').write_bytes(bytes(transitions))
    # Object budget includes only the new decoder; integration can change it.
    avr=out/'tiles-avr.o'
    avr_include=out/'avr-include';avr_include.mkdir(exist_ok=True)
    (avr_include/'uzebox.h').write_text('#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-std=c99','-Os','-ffunction-sections',
        '-fstack-usage','-I'+str(avr_include),'-c',str(ROOT/'src/PunchOutNativeTiles.c'),'-o',str(avr)],check=True)
    avr_size=subprocess.check_output([tool('avr-size'),str(avr)],text=True)
    avr_stack=(out/'tiles-avr.su').read_text()
    for name,digest in bindings.items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest
    report=dict(passed=True,status='complete',runtime_integrated=False,ship_eligible=False,
        seed=a.seed,legal_descriptors=len(POSES),descriptor_cases=2*len(POSES),pending_flag_cases=256,
        fuzz_commands=a.fuzz_commands,capture_fields=capture_fields,capture_commands=consumed,
        cases=total,ordered_tile_writes=written,persistent_ppu_bytes_checked=checked_bytes,
        captures_driven_by_native_core=a.packed is not None,
        max_writes_per_command=max_writes,captures=capture_reports,
        stream_first=first,stream_last=last,original_stream_bytes_read=len(read_addresses),
        contiguous_stream_pool_bytes=len(stream),pose_descriptor_bytes=435,
        persistent_shadow_locations=len(shadow_addresses),
        persistent_shadow_attribute_bytes=sum((addr&1023)>=960 for addr in shadow_addresses),
        avr_object_size=avr_size,avr_static_stack=avr_stack,
        final_raster_verified=False,whole_bout_pacing_verified=False,
        source_bindings=bindings,
        stream_pool_sha256=hashlib.sha256(stream).hexdigest())
    report_path.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','captures')},indent=2))


if __name__=='__main__':main()
