#!/usr/bin/env python3
"""Exercise SC57 retention/partial-write recovery and actual kernel SPI.

No frontend deadline/publication is inferred from cache capacity. All clocks
include the actual source decoder/cache calls, not a host-expanded backend.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import host_compiler,tool
from native_cache_spi import CacheSPI
from pack_native_packet_rows import restore
from pose_avr_test_cpu import load,run

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    manifest=json.loads(bind(a.layouts/'validation.json'));assert manifest['passed'] and manifest['source_cache']=='SC57'
    for path,digest in manifest['source_bindings'].items():bind(Path(path),digest)
    fixtures=[]
    for case in manifest['cases']:
        match=case['match'];image=bind(a.layouts/f'fight-{match:02}.bin',case['sha256'])
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));packet=bytearray(layout['packed_records']['bytes'])
        for s in layout['packed_records']['segments']:packet[s['logical']:s['logical']+s['bytes']]=image[s['address']:s['address']+s['bytes']]
        records=[restore(packet,i) for i in range(layout['packed_records']['records'])]
        fixtures.append((match,image,layout,records))
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=out/'cache.c';shim.write_text('''#include <string.h>
#include "PunchOutNativeSourceCache.h"
#ifndef __AVR__
u8 image[131072],po_epoch,po_native_prepare_open=1,mode,fault_write=1;
unsigned reads,writes,fault_at,partial,faults;
u8 read_sizes[64];
static u8 physical(u32 a,u8 *to,const u8 *from,u8 n){
 if(!n || a>=131072UL || a+n>131072UL || (u32)(u16)a+n>65536UL)return 0;
 unsigned index=from?++writes:++reads;u8 fault=mode && index==fault_at && (from?fault_write:!fault_write);
 if(!from && index<=64)read_sizes[index-1]=n;
 u8 count=fault?(partial<n?partial:n):n;
 if(from)memcpy(image+a,from,count);else memcpy(to,image+a,count);
 if(fault){++faults;if(mode==2)++po_epoch;if(mode==3)po_native_prepare_open=0;return mode!=1;}
 return 1;
}
u8 PO_NativeSourceCache_IsOpen(void){return po_native_prepare_open;}
u8 PO_NativeSourceCache_Epoch(void){return po_epoch;}
u8 PO_NativeRowStorage_Epoch(void){return po_epoch;}
u8 PO_NativeSourceCache_Read(u32 a,u8 *to,u8 n){return physical(a,to,0,n);}
u8 PO_NativeSourceCache_Write(u32 a,const u8 *from,u8 n){return physical(a,0,from,n);}
u8 PO_NativeRowStorage_ReadPhysical(u32 a,u8 *to,u8 n){return physical(a,to,0,n);}
#else
volatile u8 po_epoch,po_native_prepare_open;
#endif
u8 error_of(PO_NativeSourceCache *s){return s->error;}
u8 cache_size(void){return sizeof(PO_NativeSourceCache);}
''')
    sources=[ROOT/'src'/name for name in ('PunchOutNativeSourceCache.c','PunchOutNativeDirectRecords.c','PunchOutNativePacket.c')]
    flags=['-I'+str(out),'-I'+str(ROOT/'src')];library=out/'cache.so'
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*flags,*map(str,sources),str(shim),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));memory=(C.c_ubyte*131072).in_dll(lib,'image')
    functions={name:getattr(lib,'PO_NativeSourceCache_'+name) for name in ('Init','Begin','Protect','Probe','Seal','Get','Ready')}
    functions['Init'].argtypes=[C.c_void_p,C.c_void_p,C.c_void_p]
    for name in ('Begin','Seal','Ready'):functions[name].argtypes=[C.c_void_p]
    functions['Protect'].argtypes=[C.c_void_p,C.c_uint32];functions['Get'].argtypes=[C.c_void_p,C.c_uint32,C.c_void_p]
    functions['Probe'].argtypes=functions['Get'].argtypes
    for fn in functions.values():fn.restype=C.c_ubyte
    direct=lib.PO_NativeDirectRecords_Init;direct.argtypes=[C.c_void_p,C.c_ubyte];direct.restype=C.c_ubyte
    error=lib.error_of;error.argtypes=[C.c_void_p];error.restype=C.c_ubyte
    controls={name:C.c_uint.in_dll(lib,name) for name in ('reads','writes','fault_at','partial','faults')}
    epoch=C.c_ubyte.in_dll(lib,'po_epoch');opened=C.c_ubyte.in_dll(lib,'po_native_prepare_open');mode=C.c_ubyte.in_dll(lib,'mode')
    fault_write=C.c_ubyte.in_dll(lib,'fault_write');read_sizes=(C.c_ubyte*64).in_dll(lib,'read_sizes')
    state=(C.c_ubyte*96)();work=(C.c_ubyte*450)();records_state=(C.c_ubyte*32)();answer=(C.c_ubyte*12)()
    sp=C.cast(C.byref(state,8),C.c_void_p);wp=C.cast(C.byref(work,1),C.c_void_p);rp=C.cast(C.byref(records_state,8),C.c_void_p)
    ap=C.cast(C.byref(answer,4),C.c_void_p);rng=random.Random(0x4695701)
    def reset_controls():
        mode.value=0
        for value in controls.values():value.value=0
    def start(image,match,expected=True):
        reset_controls();opened.value=1;epoch.value=0;memory[:]=image
        state[:]=b'\xa5'*96;work[:]=b'\xa5'*450;records_state[:]=b'\xa5'*32
        assert direct(rp,match);before=bytes(state)
        assert bool(functions['Init'](sp,wp,rp))==expected
        if not expected:assert bytes(state)==before
        assert work[:]==[165]*450
    def get(rid,expected,success=True):
        answer[:]=b'\xa5'*12;ok=functions['Get'](sp,rid,ap)
        assert bool(ok)==success,('Get',rid,ok,error(sp))
        assert answer[:4]==answer[8:]==[165]*4 and work[0]==work[449]==165
        if not success:assert bytes(answer)==b'\xa5'*12;return None
        at=int.from_bytes(bytes(answer[4:8]),'little');assert bytes(memory[at:at+22])==expected
        return at
    host_records=host_fields=hot_hits=host_faults=0;read_faults=malformed=0;warm=None
    for match,image,layout,records in fixtures:
        start(image,match);all_ids=list(range(len(records)));first=True
        for offset in range(0,len(records),144):
            ids=all_ids[offset:offset+144];epoch.value=(epoch.value+1)&255
            assert functions['Begin'](sp)
            for rid in ids:assert functions['Protect'](sp,rid)
            assert functions['Seal'](sp)
            output={rid:get(rid,records[rid]) for rid in ids}
            before_io=(controls['reads'].value,controls['writes'].value)
            for rid in reversed(ids):assert get(rid,records[rid])==output[rid];hot_hits+=1
            assert before_io==(controls['reads'].value,controls['writes'].value)
            assert functions['Ready'](sp)
            for rid,at in output.items():assert bytes(memory[at:at+22])==records[rid]
            host_records+=len(ids);host_fields+=1
            if match==11 and first:warm=bytes(memory)
            first=False
        # A changed field requests the retained half LAST. Protect must keep
        # those IDs alive while the new half replaces old, unneeded slots.
        retained=list(range(len(records)-72,len(records)));new=list(range(72))
        assert functions['Begin'](sp)
        staged={}
        for rid in retained+new:
            answer[:]=b'\xa5'*12;status=functions['Probe'](sp,rid,ap);assert status in (1,2)
            if status==2:
                at=int.from_bytes(bytes(answer[4:8]),'little');assert bytes(memory[at:at+22])==records[rid];staged[rid]=at
            else:assert bytes(answer)==b'\xa5'*12
        assert functions['Seal'](sp)
        output={rid:staged[rid] if rid in staged else get(rid,records[rid]) for rid in new+retained}
        assert functions['Ready'](sp)
        for rid,at in output.items():assert bytes(memory[at:at+22])==records[rid]
        assert functions['Begin'](sp)
        for rid in retained+new:assert functions['Protect'](sp,rid)
        assert functions['Seal'](sp)
        assert get(100,records[100],False) is None and error(sp)==4
        print('PASS host cache all IDs',match,len(records),'records',flush=True)
    # Interrupted/failed fills: every persisted write and every byte prefix,
    # on a genuinely occupied slot. Any valid tag must describe complete data.
    match,_,layout,records=fixtures[11];assert warm is not None
    pixels=layout['native_source_cache']['pixels'];tags=layout['native_source_cache']['tags']
    def occupied():
        start(warm,match);assert functions['Begin'](sp)
        for rid in range(1,144):assert functions['Protect'](sp,rid)
        assert functions['Seal'](sp);reset_controls()
    dirty_at=31232+28
    for kind in (1,2,3):
        for when,size in ((1,1),(2,22),(3,128),(4,128),(5,32),(6,1)):
            for prefix in range(size+1):
                occupied();mode.value=kind;controls['fault_at'].value=when;controls['partial'].value=prefix
                get(500,records[500],when>2);assert not functions['Ready'](sp) and controls['faults'].value==1
                if not memory[dirty_at]:
                    for slot in range(144):
                        rid=int.from_bytes(bytes(memory[tags+slot*2:tags+slot*2+2]),'little')
                        if rid<32768:assert rid<len(records) and bytes(memory[pixels+slot*22:pixels+slot*22+22])==records[rid]
                reset_controls();opened.value=1;assert direct(rp,match);assert functions['Begin'](sp) and functions['Seal'](sp)
                get(500,records[500]);assert functions['Ready'](sp);host_faults+=1
    occupied();get(500,records[500]);source_read_sizes=list(read_sizes[:controls['reads'].value])
    fault_write.value=0
    for kind in (1,2,3):
        for when,size in enumerate(source_read_sizes,1):
            for prefix in range(size+1):
                occupied();mode.value=kind;controls['fault_at'].value=when;controls['partial'].value=prefix
                get(500,records[500],False);assert not functions['Ready'](sp)
                assert controls['writes'].value==0 and not memory[dirty_at]
                reset_controls();opened.value=1;assert direct(rp,match);assert functions['Begin'](sp) and functions['Seal'](sp)
                get(500,records[500]);assert functions['Ready'](sp);read_faults+=1
    fault_write.value=1
    # No admission, malformed IDs and old image cannot silently publish.
    occupied();opened.value=0;get(0,records[0],False);assert error(sp)==3
    for rid in (len(records),65535,131072,0xffffffff):
        occupied();get(rid,records[0],False);assert error(sp)==1
    old=bind(ROOT/'build/native-extended-rows-v55/fight-11.bin');start(old,11,False)
    valid=fixtures[11][1];directory=31232
    changes=[(0,b'BAD!'),(4,b'\0'),(5,b'\0'),(6,b'\x09'),(7,b'\1'),
        (8,(65530).to_bytes(3,'little')),(8,(32768).to_bytes(3,'little')),
        (11,valid[directory+8:directory+11]),(14,b'\0\0\0'),(17,b'\0\0\0'),
        (20,valid[directory+17:directory+20]),(26,b'\0\0'),(28,b'\2'),(29,b'\1')]
    for at,raw in changes:
        bad=bytearray(valid);bad[directory+at:directory+at+len(raw)]=raw;start(bad,11,False);malformed+=1
    # Actual AVR cache + decoder + real kernel read AND write routines.
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0];compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    objects=[];avr_flags=['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections',*flags,'-I'+str(ROOT/'kernel')]
    for path in [*sources,ROOT/'src/PlayableNativeRows.c',ROOT/'src/PlayableNativeSourceCache.c',ROOT/'src/NativeSourceWrite22.s',ROOT/'kernel/spiram.s',shim]:
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*avr_flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    elf,binary=out/'cache.elf',out/'cache.bin';roots=['PO_NativeDirectRecords_Init','PO_NativeSourceCache_Write','cache_size',*['PO_NativeSourceCache_'+n for n in functions]]
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-flto','-Wl,--gc-sections,--relax',
        *['-Wl,-u,'+name for name in roots],*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    sections=subprocess.check_output([tool('avr-size'),'-A',str(elf)],text=True)
    sizes={line.split()[0]:int(line.split()[1]) for line in sections.splitlines() if line.startswith('.')}
    assert sizes.get('.data',0)==0 and sizes.get('.bss',0)==2,sizes
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');mem=bytearray(65536)
    mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
    maximum_stack=maximum_call=avr_calls=0;minimum_gap=minimum_write_gap=999999;timings=[];call_stats={}
    deadline=None;elapsed=0;expired=False
    def addr(name):return symbols[name]&65535
    def call(name,args):
        nonlocal maximum_stack,maximum_call,avr_calls,minimum_gap,minimum_write_gap,elapsed,expired
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);regs.update(args);final={}
        def instruction(pc,cycle,r,m):
            nonlocal expired
            if deadline is not None and not expired and elapsed+cycle>=deadline:
                expired=True;m[addr('po_native_prepare_open')]=0;m[addr('po_epoch')]=(m[addr('po_epoch')]+1)&255
        value,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=2000000,instruction_hook=instruction)
        assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i not in args)
        assert mem[0x5d]|mem[0x5e]<<8==4351
        assert all(0x20<=at<0x60 or 0x640<=at<0x650 or 0x680<=at<0x694 or 0x700<=at<0x704 or
            0x900<=at<0xac0 or 0xd00<=at<=4351 for at in writes),(name,[hex(at) for at in writes if at>=0x100 and not(0x640<=at<0x650 or 0x680<=at<0x694 or 0x700<=at<0x704 or 0x900<=at<0xac0 or at>=0xd00)])
        stack=[at for at in writes if at>=0xd00];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        maximum_call=max(maximum_call,clocks);minimum_gap=min(minimum_gap,bus.minimum_read_gap);minimum_write_gap=min(minimum_write_gap,bus.minimum_payload_write_gap);avr_calls+=1
        elapsed+=clocks
        stats=call_stats.setdefault(name,dict(calls=0,clocks=0,maximum=0));stats['calls']+=1;stats['clocks']+=clocks;stats['maximum']=max(stats['maximum'],clocks)
        return value,clocks
    for match,image,layout,records in fixtures:
        bus=CacheSPI(bytearray(image),mem);mem[addr('po_epoch')]=0;mem[addr('po_native_prepare_open')]=1
        mem[0x67f:0x695]=b'\xa5'*22;mem[0x8ff:0xac1]=b'\xa5'*450
        assert call('PO_NativeDirectRecords_Init',{24:0x40,25:6,22:match})[0]
        assert call('cache_size',{})[0]==20
        assert call('PO_NativeSourceCache_Init',{24:0x80,25:6,22:0,23:9,20:0x40,21:6})[0]
        for tag,ids in (('cold',list(range(144))),('hot',list(reversed(range(144)))),('replace',list(range(144,288)))):
            cycles=0;mem[addr('po_epoch')]=(mem[addr('po_epoch')]+1)&255
            before_stats={name:stats['clocks'] for name,stats in call_stats.items()}
            ok,clocks=call('PO_NativeSourceCache_Begin',{24:0x80,25:6});assert ok;cycles+=clocks
            staged={}
            for rid in ids:
                mem[0x6ff:0x705]=b'\xa5'*6
                status,clocks=call('PO_NativeSourceCache_Probe',{24:0x80,25:6,20:rid&255,21:rid>>8,22:0,23:0,18:0,19:7});assert status in (1,2);cycles+=clocks
                if status==2:
                    at=int.from_bytes(mem[0x700:0x704],'little');assert bus.image[at:at+22]==records[rid];staged[rid]=at
                else:assert mem[0x6ff:0x705]==b'\xa5'*6
            ok,clocks=call('PO_NativeSourceCache_Seal',{24:0x80,25:6});assert ok;cycles+=clocks
            saved_addresses=[];stores=len(bus.stores)
            for rid in ids:
                if rid in staged:
                    saved_addresses.append((rid,staged[rid]));continue
                mem[0x6ff:0x705]=b'\xa5'*6
                ok,clocks=call('PO_NativeSourceCache_Get',{24:0x80,25:6,20:rid&255,21:rid>>8,22:0,23:0,18:0,19:7});assert ok;cycles+=clocks
                at=int.from_bytes(mem[0x700:0x704],'little');assert bus.image[at:at+22]==records[rid];saved_addresses.append((rid,at))
                assert mem[0x6ff]==mem[0x704]==mem[0x67f]==mem[0x694]==mem[0x8ff]==mem[0xac0]==165
            ok,clocks=call('PO_NativeSourceCache_Ready',{24:0x80,25:6});assert ok;cycles+=clocks
            if tag=='hot':assert len(bus.stores)==stores
            for rid,at in saved_addresses:assert bus.image[at:at+22]==records[rid]
            allowed=set(range(layout['native_source_cache']['pixels'],layout['native_source_cache']['pixels']+3168))|set(range(layout['native_source_cache']['tags'],layout['native_source_cache']['tags']+288))|{dirty_at}
            assert all(at in allowed for at,v in bus.stores)
            timings.append(dict(match=match,field=tag,records=144,clocks=cycles,persisted_bytes=len(bus.stores)-stores,
                per_API_clocks={name:stats['clocks']-before_stats.get(name,0) for name,stats in call_stats.items() if stats['clocks']>before_stats.get(name,0)}))
        print('PASS AVR source cache',match,[t['clocks'] for t in timings[-3:]],flush=True)
    # An optimistic124440-clock window excludes gameplay/outer-IRQ cost.
    # A completely cold cache MUST fail admission rather than become ready.
    match,image,layout,records=fixtures[11];bus=CacheSPI(bytearray(image),mem)
    mem[addr('po_epoch')]=0;mem[addr('po_native_prepare_open')]=1
    assert call('PO_NativeDirectRecords_Init',{24:0x40,25:6,22:match})[0]
    assert call('PO_NativeSourceCache_Init',{24:0x80,25:6,22:0,23:9,20:0x40,21:6})[0]
    elapsed=0;deadline=124440;expired=False;completed=0
    assert call('PO_NativeSourceCache_Begin',{24:0x80,25:6})[0]
    assert call('PO_NativeSourceCache_Seal',{24:0x80,25:6})[0]
    for rid in range(144):
        ok,_=call('PO_NativeSourceCache_Get',{24:0x80,25:6,20:rid&255,21:rid>>8,22:0,23:0,18:0,19:7})
        if not ok:break
        completed+=1
    assert expired and completed<144 and not call('PO_NativeSourceCache_Ready',{24:0x80,25:6})[0]
    deadline_result=dict(clocks=elapsed,limit=deadline,completed_sources=completed,ready=False,detected=True)
    deadline=None
    # Exhaust the general writer's byte count and both legal bank ends.
    # Completed-transfer modeling catches premature CS and short payload gaps.
    write_cases=0;write_rejections=0;pattern=rng.randbytes(255);mem[0xb00:0xbff]=pattern
    for bank in range(2):
        for n in range(1,256):
            at=(bank+1)*65536-n;bus=CacheSPI(bytearray(131072),mem)
            assert call('PO_NativeSourceCache_Write',{22:at&255,23:at>>8&255,24:at>>16,25:0,20:0,21:11,18:n})[0]
            assert bus.image[at:at+n]==pattern[:n] and bus.stores==list(enumerate(pattern[:n],at))
            assert bus.port&16 and bus.pending is None and bus.pending_store is None
            write_cases+=1
    for at,n in ((0,0),(65535,2),(131071,2),(131072,1)):
        bus=CacheSPI(bytearray(131072),mem)
        assert not call('PO_NativeSourceCache_Write',{22:at&255,23:at>>8&255,24:at>>16,25:0,20:0,21:11,18:n})[0]
        assert not bus.stores and not bus.reads and bus.pending is None;write_rejections+=1
    for path in [*sources,shim,library,elf,binary,out/'uzebox.h',Path(__file__),ROOT/'tools/native_cache_spi.py',
        ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/test_native_packet_raster.py',ROOT/'kernel/spiram.s',
        ROOT/'src/PunchOutNativeSourceCache.h',ROOT/'src/PlayableNativeSourceCache.c',ROOT/'src/NativeSourceWrite22.s',ROOT/'src/PlayableNativeRows.c']:bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=compiler,LTO=True,
        host_source_records=host_records,host_source_fields=host_fields,host_hot_hits=hot_hits,
        partial_write_faults_and_recoveries=host_faults,read_faults_and_recoveries=read_faults,
        malformed_layout_rejections=malformed,deadline_rejection=deadline_result,AVR_calls=avr_calls,AVR_profiles=14,
        general_writer_AVR_cases=write_cases,general_writer_range_rejections=write_rejections,
        real_kernel_SPI_reads_and_writes=True,completed_transfer_model=True,minimum_SPI_read_gap=minimum_gap,
        minimum_payload_write_gap=minimum_write_gap,
        maximum_component_stack_bytes=maximum_stack,maximum_call_clocks=maximum_call,
        linked_test_text_bytes=binary.stat().st_size,cache_state_bytes=20,workspace_bytes=448,
        new_cache_static_SRAM_bytes=0,field_timings=timings,
        call_stats=call_stats,
        whole_game_preparation_deadline_verified=False,front_publication_implemented=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
