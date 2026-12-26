#!/usr/bin/env python3
"""Run actual AVR source preparation followed by the hybrid video ISR.

Uses allocated Sandman base-pose records, real SPI writes, and the raster's
actual448-byte workspace. The driver builds/publishes commands outside a
deadline: this is component integration, not a native gameplay frontend.
Actor entries are deliberately blank, as in the v56 isolated ISR proof.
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
from native_pose_forest import restore as restore_poses
from pack_native_packet_rows import restore
from pose_avr_test_cpu import load,run
from probe_128k_round_buffers import resource
from test_native_direct_hybrid import Span,Plan,window
from test_native_packet_raster import TimedSPI

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True)
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--isr',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for source,digest in value['source_bindings'].items():bind(Path(source),digest)
        return value
    allocated=report(a.layouts/'validation.json');cached=report(a.cache/'validation.json')
    original=report(a.isr/'validation.json')
    assert allocated['source_cache']=='SC57' and cached['real_kernel_SPI_reads_and_writes']
    assert original['complete_ISR_timing_verified']
    match=11;image=bind(a.layouts/f'fight-{match:02}.bin')
    layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
    packet=bytearray(layout['packed_records']['bytes']);parts=layout['packed_records']['segments']
    for part in parts:packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
    records=[restore(packet,i) for i in range(layout['packed_records']['records'])]
    count,height=struct.unpack_from('<HB',image,32778);base=struct.unpack_from('<I',image,32800)[0];programs=[]
    top=image[32781]+image[32782];assert 1<=height<=149
    for i in range(count):
        at,token=struct.unpack_from('<HH',image,33088+i*4);parent=token>>9
        programs.append(dict(parent=parent-1 if parent else None,program=image[base+at:base+at+(token&511)]))
    poses=restore_poses(programs,height)
    (out/'uzebox.h').write_bytes((a.cache/'uzebox.h').read_bytes())
    flags=['-I'+str(out),'-I'+str(ROOT/'src')]
    source=ROOT/'src/PunchOutNativeDirectRaster.c';library=out/'plan.so'
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*flags,str(source),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));plan=lib.PO_NativeDirectRaster_Plan
    plan.argtypes=[C.POINTER(Span),C.c_ubyte,C.c_ubyte,C.c_ubyte,C.POINTER(Plan)];plan.restype=C.c_ubyte
    def describe(rid,x,start,wide):
        offset,code=struct.unpack_from('<HB',packet,12+rid*3);prefix,length=window(code);physical=0
        if length:
            logical=12+3*len(records)+offset
            part=next(s for s in parts if s['logical']<=logical and logical+length<=s['logical']+s['bytes'])
            physical=part['address']+logical-part['logical']
        output=Plan();assert plan(C.byref(Span(physical,prefix,length)),x,start,wide,C.byref(output))
        return output.address,output.kind,output.code
    def rows(pose,start,wide):
        result={}
        for y in range(80,224):
            if not 0<=y-top<height:continue
            rid,x=struct.unpack_from('<HB',poses[pose],(y-top)*3);x+=16
            physical,kind,code=describe(rid,x,start,wide)
            # The hidden seed has no previous trim. It requires a complete
            # source even when this row would otherwise use the masked body.
            if y==80 and kind==2:kind=3;code=21
            result[y]=dict(rid=rid,x=x,address=physical,kind=kind,code=code)
        return result
    worst={wide:max(range(count),key=lambda pose:len({r['rid'] for r in rows(pose,64 if wide else 48,wide).values() if r['kind']==3})) for wide in (0,1)}
    most_masked=max(range(count),key=lambda pose:sum(r['kind']==2 for r in rows(pose,48,0).values()))
    loaded={name:load(a.isr/name/'raster.elf') for name in ('reference','hybrid')}
    flashes={name:bind(a.isr/name/'raster.bin').ljust(65536,b'\0') for name in loaded}
    program,symbols=loaded['hybrid']
    shim=out/'fixture.c';shim.write_text('''#include "PunchOutNativeSourceCache.h"
u8 fixture_commands(u32 at,const u8 *data,u8 n){return PO_NativeSourceCache_Write(at,data,n);}
''')
    sources=[ROOT/'src'/name for name in ('PunchOutNativeSourceCache.c','PunchOutNativeDirectRecords.c',
        'PunchOutNativePacket.c','PlayableNativeRows.c','PlayableNativeSourceCache.c','NativeSourceWrite22.s')]
    sources+=[ROOT/'kernel/spiram.s',shim]
    objects=[];avr_flags=['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections',*flags,'-I'+str(ROOT/'kernel')]
    for path in sources:
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else []
        subprocess.run([tool('avr-gcc'),*avr_flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    roots=['PO_NativeDirectRecords_Init','fixture_commands',*['PO_NativeSourceCache_'+n for n in ('Init','Begin','Probe','Seal','Get','Ready')]]
    elf,binary=out/'prepare.elf',out/'prepare.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-flto','-Wl,--gc-sections,--relax,-Ttext=0x8000',
        '-Wl,--defsym=po_epoch='+hex(symbols['po_epoch']),'-Wl,--defsym=po_native_prepare_open=0x800588',
        *['-Wl,-u,'+name for name in roots],*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    prep,ps=load(elf);assert not(set(program)&set(prep))
    program={**program,**prep};symbols={**symbols,**ps}
    assert max(prep)<65536 and len(flashes['hybrid'].rstrip(b'\0'))<32768
    flash=bytearray(flashes['hybrid']);raw=bind(binary);flash[32768:32768+len(raw)]=raw
    cartridge=bind(ROOT/'default/PUNCHOUT.UZE');crowd=resource(cartridge,96)
    mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5;mem[0x25]=1
    def addr(name):return symbols[name]&65535
    def put(name,value,n=1):mem[addr(name):addr(name)+n]=value.to_bytes(n,'little')
    put('po_epoch',77);put('po_native_prepare_open',1)
    bus=CacheSPI(bytearray(image),mem);rng=random.Random(0x4695702);max_stack=0;prep_calls=0
    def call(name,args):
        nonlocal max_stack,prep_calls
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);regs.update(args);final={}
        result,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=2000000)
        assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i not in args)
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None
        allowed=set(range(0x20,0x60))|set(range(0x640,0x650))|set(range(0x680,0x694))|set(range(0x700,0x71a))|set(range(addr('po_lines'),addr('po_lines')+448))|set(range(0x1000,4352))
        assert set(writes)<=allowed,(name,[hex(x) for x in set(writes)-allowed])
        stack=[at for at in writes if at>=0x1000];max_stack=max(max_stack,4352-min(stack) if stack else 0);prep_calls+=1
        return result,clocks
    assert call('PO_NativeDirectRecords_Init',{24:0x40,25:6,22:match})[0]
    assert call('PO_NativeSourceCache_Init',{24:0x80,25:6,22:addr('po_lines')&255,23:addr('po_lines')>>8,20:0x40,21:6})[0]
    cases=[];minimum_gap=999999;command=layout['fixed_addresses']['command_front']
    scenarios=((worst[0],0,48,7,False),(worst[0],0,48,7,True),
        (most_masked,0,48,7,False),(most_masked,1,64,0,True),(most_masked,1,64,0,False))
    for scenario,(pose,wide,start,flag,pcm) in enumerate(scenarios):
        selected=rows(pose,start,wide);hard=sorted({r['rid'] for r in selected.values() if r['kind']==3})
        put('po_native_prepare_open',1);saved_persistent=bytes(mem[addr('po_storage'):addr('po_lines')])
        clocks=0;hits=0;cached_addresses={};stores=len(bus.stores)
        ok,c=call('PO_NativeSourceCache_Begin',{24:0x80,25:6});assert ok;clocks+=c
        for rid in hard:
            status,c=call('PO_NativeSourceCache_Probe',{24:0x80,25:6,20:rid&255,21:rid>>8,22:0,23:0,18:0,19:7});assert status in (1,2);clocks+=c
            if status==2:cached_addresses[rid]=int.from_bytes(mem[0x700:0x704],'little');hits+=1
        ok,c=call('PO_NativeSourceCache_Seal',{24:0x80,25:6});assert ok;clocks+=c
        for rid in hard:
            if rid in cached_addresses:continue
            ok,c=call('PO_NativeSourceCache_Get',{24:0x80,25:6,20:rid&255,21:rid>>8,22:0,23:0,18:0,19:7});assert ok;clocks+=c
            cached_addresses[rid]=int.from_bytes(mem[0x700:0x704],'little')
        ok,c=call('PO_NativeSourceCache_Ready',{24:0x80,25:6});assert ok;clocks+=c
        cache_writes=len(bus.stores)-stores;reference=bytearray(131072)
        blank=symbols['po_native_blank']//2;reference_blank=loaded['reference'][1]['po_mac_row_0']//2;commands=bytearray()
        for index,y in enumerate([*range(81,232),80]):
            r=selected.get(y);raw=records[r['rid']] if r else bytes(22)
            physical=(cached_addresses[r['rid']] if r['kind']==3 else layout['native_source_cache']['zero'] if r['kind']==4 else r['address']) if r else layout['native_source_cache']['zero']
            x=r['x'] if r else 88;code=r['code'] if r else 21
            if r and r['kind']!=2:assert bus.image[physical:physical+22]==raw
            if y==80:assert code==21 and bus.image[physical:physical+22]==raw
            full=0x2000+index*22;reference[full:full+22]=raw
            record=struct.pack('<HBHBHBB',physical&65535,(x-16)|((physical>>16)*128),blank,88,blank,88,code)
            assert len(record)==10;commands+=record
            refcmd=struct.pack('<HBHBHB',full,(x-16),reference_blank,88,reference_blank,88)
            reference[command+index*9:command+index*9+9]=refcmd
        # Ready has committed every tag and forbids further lookups. Its
        # workspace can now stage commands before the raster clears it.
        scratch=addr('po_lines')
        for offset in range(0,len(commands),120):
            chunk=commands[offset:offset+120];mem[scratch:scratch+len(chunk)]=chunk;at=command+offset
            ok,c=call('fixture_commands',{22:at&255,23:at>>8&255,24:at>>16,25:0,20:scratch&255,21:scratch>>8,18:len(chunk)});assert ok;clocks+=c
        assert bus.image[command:command+len(commands)]==commands
        assert bytes(mem[addr('po_storage'):addr('po_lines')])==saved_persistent
        if scenario in (1,4):assert hits==len(hard) and cache_writes==0
        work_before=bytes(mem[addr('po_lines'):addr('po_lines')+448]);put('po_native_prepare_open',0)
        tables=image[31744:32512];blue=image[32816];mutable=image[31552]
        mem[0x100:0x400]=tables
        put('po_enabled',1);put('po_scene',0);put('po_blue',blue);put('sync_pulse',250)
        put('po_ring_palette',addr('po_ring_lookup')>>8);put('po_ring_base',0,2)
        crowd_front=layout['fixed_addresses']['crowd_front'];put('po_crowd_front',crowd_front&65535,2)
        put('po_command_front',command&65535,2);put('po_triplet_mutable',mutable);put('po_mac_color',0)
        mem[addr('po_mac_fade'):addr('po_mac_fade')+4]=bytes((114,183,23,255))
        profile_at=512+crowd[8]*32+3840;upper=crowd[profile_at+320:profile_at+896];workspace=addr('po_ring_lookup');storage=addr('po_storage')
        mem[workspace+64:workspace+256]=upper[:192];mem[workspace-192:workspace]=upper[192:384];mem[0x140:0x200]=upper[384:]
        mem[storage+552:storage+588]=upper[384+mutable-64:384+mutable-64+36]
        mem[storage+588:storage+594]=bytes(tables[mutable+6*k] for k in range(6))
        for spi in (bus.image,reference):
            spi[65536:65536+1280]=bytes((64,))*1280;spi[crowd_front:crowd_front+2560]=bytes((64,))*2560
        meta=addr('po_triplet_meta');mem[meta+1]=flag;mem[meta+2]=start
        gap=176-start if wide else 0;mem[0x4b]=gap;put('po_native_erase_gap',gap);put('po_native_initial_trim',selected[81]['code'] if 81 in selected else 21)
        put('ApuNoiseMode',128 if pcm else 0)
        if pcm:
            put('po_pcm_div',1);put('po_pcm_read',75);mem[addr('po_pcm'):addr('po_pcm')+76]=bytes((i*37+11)&255 for i in range(76))
        results=[];initial=bytes(mem);epoch=mem[addr('po_epoch')];stores=len(bus.stores)
        for variant in ('reference','hybrid'):
            if variant=='reference':
                code_program,ss=loaded[variant];mm=bytearray(initial);spi_bus=TimedSPI(reference,mm);ff=flashes[variant]
            else:code_program,ss,mm,spi_bus,ff=program,symbols,mem,bus,flash
            video=[];sync=[];audio=[]
            def write(at,value,cycle):
                spi_bus.write(at,value,cycle)
                if at==0x28:video.append((cycle,value))
                if at==0x25:sync.append((cycle,value&1))
            def instruction(pc,cycle,r,m):
                opcode,args,_,_=code_program[pc]
                if opcode=='sts' and int(args[0],0)==0xb3:audio.append((cycle+2,r[int(args[1][1:])]))
            _,cycles,_,writes,_=run(code_program,ss['sub_video_realtime'],mm,0,epoch,addr('po_lines'),addr('po_epoch'),
                registers={i:0 for i in range(32)},preserved_registers=(),flash=ff,hardware_stack=True,
                io_read=spi_bus.read,io_write=write,instruction_hook=instruction,max_steps=600000)
            assert len(video)==192*241 and mm[addr('po_epoch')]==(epoch+1)&255
            assert mm[0x5d]|mm[0x5e]<<8==4351 and spi_bus.port&16 and spi_bus.pending is None
            results.append(dict(cycles=cycles,video=video,sync=sync,audio=audio));minimum_gap=min(minimum_gap,spi_bus.minimum_read_gap)
        assert results[0]==results[1],('cached video mismatch',scenario)
        assert len(bus.stores)==stores and bytes(mem[addr('po_lines'):addr('po_lines')+448])!=work_before
        case=dict(scenario=scenario,match=match,base_pose=pose,wide=bool(wide),KO=not flag,PCM=pcm,
            source_kind_rows={str(kind):sum(r['kind']==kind for r in selected.values()) for kind in range(1,5)},
            hard_sources=len(hard),retained_hits=hits,cache_write_bytes=cache_writes,preparation_clocks=clocks,
            preparation_includes_real_command_SPI_writes=True,driver_publication_outside_deadline=True,
            field_clocks=results[1]['cycles'],exact_video_sync_audio=True,workspace_reloaded_after_raster=scenario>0)
        case['hidden_seed_complete_source']=True
        cases.append(case);print('PASS cached hybrid field',case,flush=True)
    for path in (*sources,source,Path(__file__),elf,out/'uzebox.h',library,ROOT/'tools/native_cache_spi.py',
        ROOT/'tools/native_pose_forest.py',ROOT/'tools/pack_native_packet_rows.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        real_AVR_source_cache_and_ISR=True,actual_raster_workspace_reused=True,workspace_bytes=448,
        allocated_SPI_image_bytes=131072,real_kernel_command_writes=True,base_pose_graphics_only=True,
        synthetic_upper_and_crowd=True,blank_actor_entries=True,driver_builds_and_publishes_commands=True,
        original_ROM_gameplay_pixels_verified=False,whole_game_preparation_deadline_verified=False,
        full_target_flash_and_SRAM_fit_verified=False,maximum_preparation_stack_bytes=max_stack,
        preparation_calls=prep_calls,minimum_SPI_read_gap=minimum_gap,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
