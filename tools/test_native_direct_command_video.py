#!/usr/bin/env python3
"""Run the real C command/cache builder, atomic publisher and hybrid ISR.

Semantic Sandman strips and selected native font entries are supplied by the
fixture. Glyph/OAM/metadata frontend and a preparation deadline remain absent.
The driver never builds or publishes candidate command bytes.
"""
import argparse
import bisect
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
    shim=out/'fixture.c';shim.write_text('''#include "PunchOutNativeDirectCommands.h"
u8 command_state_bytes(void){return sizeof(PO_NativeDirectCommands);}
''')
    sources=[ROOT/'src'/name for name in ('PunchOutNativeSourceCache.c','PunchOutNativeDirectRecords.c',
        'PunchOutNativePacket.c','PlayableNativeRows.c','PlayableNativeSourceCache.c','NativeSourceWrite22.s',
        'PunchOutNativeDirectCommands.c','PunchOutNativeDirectRaster.c','PlayableNativeDirectCommands.c','NativeDirectCommandEmit.s','NativeSourceProbe.s')]
    sources+=[ROOT/'kernel/spiram.s',shim]
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0]
    compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    objects=[];avr_flags=['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections',*flags,'-I'+str(ROOT/'kernel')]
    for path in sources:
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*avr_flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    roots=['PO_NativeDirectRecords_Init','command_state_bytes','PO_NativeSourceCache_Init','PO_NativeSourceCache_Probe',
        *['PO_NativeDirectCommands_'+n for n in ('Init','Begin','Push','Finish','Publish','Row')]]
    elf,binary=out/'prepare.elf',out/'prepare.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-flto','-Wl,--gc-sections,--relax,-Ttext=0x8000',
        '-Wl,--defsym=po_epoch='+hex(symbols['po_epoch']),'-Wl,--defsym=po_native_prepare_open=0x800588',
        *['-Wl,--defsym='+n+'='+hex(symbols[n]) for n in ('po_command_front','po_native_initial_trim','po_native_erase_gap')],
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
    function_ranges=[]
    for line in subprocess.check_output([tool('avr-nm'),'-S',str(elf)],text=True).splitlines():
        words=line.split()
        if len(words)==4 and words[2] in ('t','T'):function_ranges.append((int(words[0],16),int(words[1],16),words[3]))
    function_ranges.sort();starts=[entry[0] for entry in function_ranges];profile={};API={}
    elapsed=0;deadline=None;expired=False;atomic_writes=0
    def call(name,args):
        nonlocal max_stack,prep_calls,elapsed,expired,atomic_writes
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};saved=dict(regs);regs.update(args);final={}
        last=[None,0];front=[bytes(mem[0x584:0x589])]
        def instruction(pc,cycle,*unused):
            nonlocal expired,atomic_writes
            if deadline is not None and not expired and elapsed+cycle>=deadline:
                expired=True;put('po_native_prepare_open',0);put('po_epoch',(mem[addr('po_epoch')]+1)&255)
            if name.endswith('Publish') and bytes(mem[0x584:0x589])!=front[0]:
                assert not mem[0x5f]&128,('publication with interrupts enabled',pc)
                atomic_writes+=1;front[0]=bytes(mem[0x584:0x589])
            if last[0] is not None:
                entry=function_ranges[bisect.bisect_right(starts,last[0])-1]
                label=entry[2] if entry[0]<=last[0]<entry[0]+entry[1] else 'assembly_or_padding'
                profile[label]=profile.get(label,0)+cycle-last[1]
            last[:]=[pc,cycle]
        result,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,max_steps=2000000,instruction_hook=instruction)
        API[name]=API.get(name,0)+clocks
        elapsed+=clocks
        assert final[1]==0 and all(final[i]==v for i,v in saved.items() if i not in args)
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None
        allowed=set(range(0x20,0x60))|set(range(0x640,0x650))|set(range(0x680,0x694))|set(range(0x700,0x714))|set(range(0x740,0x772))|set(range(0x800,0x8fa))|set(range(addr('po_lines'),addr('po_lines')+448))|set(range(0x1000,4352))
        if name.endswith('Publish'):allowed|=set(range(0x584,0x589))
        assert set(writes)<=allowed,(name,[hex(x) for x in set(writes)-allowed])
        stack=[at for at in writes if at>=0x1000];max_stack=max(max_stack,4352-min(stack) if stack else 0);prep_calls+=1
        return result,clocks
    assert call('PO_NativeDirectRecords_Init',{24:0x40,25:6,22:match})[0]
    assert call('PO_NativeSourceCache_Init',{24:0x80,25:6,22:addr('po_lines')&255,23:addr('po_lines')>>8,20:0x40,21:6})[0]
    blank=symbols['po_native_blank']//2
    assert call('command_state_bytes',{})[0]==50
    assert call('PO_NativeDirectCommands_Init',{24:0x40,25:7,22:0x80,23:6,20:blank&255,21:blank>>8,18:0,19:8,16:120})[0]
    zero_id=records.index(bytes(22));cases=[];minimum_gap=999999;rejected_publications=0
    scenarios=((worst[0],0,48,7,False),(worst[0],0,48,7,True),
        (most_masked,0,48,7,False),(most_masked,1,64,0,True),(most_masked,1,64,0,False))
    for scenario,(pose,wide,start,flag,pcm) in enumerate(scenarios):
        selected=rows(pose,start,wide);buffer=scenario&1
        before_profile=dict(profile);before_API=dict(API)
        command=layout['fixed_addresses']['command_back' if buffer else 'command_front']
        put('po_native_prepare_open',1);saved_persistent=bytes(mem[addr('po_storage'):addr('po_lines')])
        before_front=bytes(mem[0x584:0x589]);clocks=0;stores=len(bus.stores)
        ok,c=call('PO_NativeDirectCommands_Begin',{24:0x40,25:7,22:buffer,20:start,18:wide});assert ok;clocks+=c
        semantic={}
        for y in range(80,224):
            r=selected.get(y);rid=r['rid'] if r else zero_id;x=r['x'] if r else 88
            a_name='native_single_row_7' if y%11==0 or y in (80,223) else 'po_native_blank'
            b_name='native_single_row_12' if y%17==0 else 'po_native_blank'
            aa=symbols[a_name]//2;bb=symbols[b_name]//2
            mem[0x700:0x70b]=struct.pack('<IHHBBB',rid,aa,bb,x,88,132)
            ok,c=call('PO_NativeDirectCommands_Push',{24:0x40,25:7,22:0,23:7});assert ok;clocks+=c
            semantic[y]=(rid,x,a_name,b_name,88,132)
        mem[0x710:0x714]=bytes((165,))*4
        ok,c=call('PO_NativeDirectCommands_Finish',{24:0x40,25:7,22:0x10,23:7});assert ok;clocks+=c
        command_out,trim_out,gap_out=struct.unpack('<HBB',mem[0x710:0x714])
        assert command_out==command&65535 and gap_out==(176-start if wide else 0)
        assert bytes(mem[0x584:0x589])==before_front
        assert bytes(mem[addr('po_storage'):addr('po_lines')])==saved_persistent
        # Rejection must preserve front metadata and the caller's I flag.
        saved_epoch=mem[addr('po_epoch')]
        for fault in ('closed','epoch'):
            if fault=='closed':put('po_native_prepare_open',0)
            else:put('po_epoch',(saved_epoch+1)&255)
            mem[0x5f]=0x80
            assert not call('PO_NativeDirectCommands_Publish',{24:0x40,25:7})[0]
            assert bytes(mem[0x584:0x588])==before_front[:4] and mem[0x5f]==0x80
            rejected_publications+=1;put('po_native_prepare_open',1);put('po_epoch',saved_epoch)
        mem[0x5f]=0x80
        ok,c=call('PO_NativeDirectCommands_Publish',{24:0x40,25:7});assert ok;clocks+=c
        assert mem[0x5f]==0x80 and not mem[addr('po_native_prepare_open')]
        assert int.from_bytes(mem[0x584:0x586],'little')==command&65535 and mem[0x586]==trim_out and mem[0x587]==gap_out
        assert not call('PO_NativeDirectCommands_Publish',{24:0x40,25:7})[0]
        rejected_publications+=1
        cache_writes=sum(layout['native_source_cache']['pixels']<=at<layout['native_source_cache']['pixels']+3168 for at,v in bus.stores[stores:])
        reference=bytearray(131072);masked_rows=0
        for index,y in enumerate([*range(81,232),80]):
            rid,x,_,_,_,_=semantic.get(y,(zero_id,88,'po_native_blank','po_native_blank',88,88))
            raw=records[rid];record=bus.image[command+index*10:command+index*10+10]
            physical=int.from_bytes(record[:2],'little')|((record[2]&128)<<9)
            assert record[2]&127==x-16 and record[9]<=253
            if record[9]==21:assert bus.image[physical:physical+22]==raw
            else:
                prefix,length=window(record[9]);assert prefix+length<=19
                assert bytes(prefix)+bus.image[physical+prefix:physical+prefix+length]+bytes(22-prefix-length)==raw
                masked_rows+=1
            if y==80:assert record[9]==21
            previous=semantic.get(y-1) if y!=80 else None
            _,_,a_name,b_name,ax,bx=previous if previous else (zero_id,88,'po_native_blank','po_native_blank',88,88)
            assert record[3:9]==struct.pack('<HBHB',symbols[a_name]//2,ax,symbols[b_name]//2,bx)
            full=0x2000+index*22;reference[full:full+22]=raw
            rs=loaded['reference'][1]
            reference_a=rs['po_mac_row_0' if a_name=='po_native_blank' else a_name]//2
            reference_b=rs['po_mac_row_0' if b_name=='po_native_blank' else b_name]//2
            reference[command+index*9:command+index*9+9]=struct.pack('<HBHBHB',full,x-16,reference_a,ax,reference_b,bx)
        assert trim_out==bus.image[command+9]
        work_before=bytes(mem[addr('po_lines'):addr('po_lines')+448])
        tables=image[31744:32512];blue=image[32816];mutable=image[31552]
        mem[0x100:0x400]=tables
        put('po_enabled',1);put('po_scene',0);put('po_blue',blue);put('sync_pulse',250)
        put('po_ring_palette',addr('po_ring_lookup')>>8);put('po_ring_base',0,2)
        crowd_front=layout['fixed_addresses']['crowd_front'];put('po_crowd_front',crowd_front&65535,2)
        put('po_triplet_mutable',mutable);put('po_mac_color',0)
        mem[addr('po_mac_fade'):addr('po_mac_fade')+4]=bytes((114,183,23,255))
        profile_at=512+crowd[8]*32+3840;upper=crowd[profile_at+320:profile_at+896];workspace=addr('po_ring_lookup');storage=addr('po_storage')
        mem[workspace+64:workspace+256]=upper[:192];mem[workspace-192:workspace]=upper[192:384];mem[0x140:0x200]=upper[384:]
        mem[storage+552:storage+588]=upper[384+mutable-64:384+mutable-64+36]
        mem[storage+588:storage+594]=bytes(tables[mutable+6*k] for k in range(6))
        for spi in (bus.image,reference):
            spi[65536:65536+1280]=bytes((64,))*1280;spi[crowd_front:crowd_front+2560]=bytes((64,))*2560
        meta=addr('po_triplet_meta');mem[meta+1]=flag;mem[meta+2]=start
        gap=176-start if wide else 0;mem[0x4b]=gap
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
            actual_masked_rows=masked_rows,cache_pixel_write_bytes=cache_writes,preparation_clocks=clocks,
            preparation_includes_real_command_SPI_writes=True,C_builder_and_atomic_publication=True,
            field_clocks=results[1]['cycles'],exact_video_sync_audio=True,workspace_reloaded_after_raster=scenario>0)
        case['hidden_seed_complete_source']=True
        case['per_function_clocks']={n:c-before_profile.get(n,0) for n,c in profile.items() if c>before_profile.get(n,0)}
        case['per_API_clocks']={n:c-before_API.get(n,0) for n,c in API.items() if c>before_API.get(n,0)}
        cases.append(case);print('PASS C-built hybrid field',case,flush=True)
    # Exhaust all325 batch positions over the25 supported capacities. The
    # portable C reference is checked separately by the all-ID host proof.
    emit_cases=0
    for capacity in range(10,251,10):
        for used in range(0,capacity,10):
            put('po_native_prepare_open',1)
            mem[0x740+41]=mem[addr('po_epoch')];mem[0x740+45]=used;mem[0x740+46]=capacity
            prefix=rng.randbytes(capacity);previous=rng.randbytes(6);source_bytes=rng.randbytes(3);trim=rng.randrange(254)
            mem[0x800:0x800+capacity]=prefix;mem[0x740+17:0x740+23]=previous;mem[0x700:0x703]=source_bytes
            count=len(bus.stores);target=(65536+int.from_bytes(mem[0x748:0x74a],'little'))+1520-capacity
            expected=bytearray(prefix);expected[used:used+10]=source_bytes+previous+bytes((trim,))
            assert call('PO_NativeDirectCommands_Emit',{24:0x40,25:7,22:0,23:7,20:trim,18:151,19:0})[0]
            assert mem[0x800:0x800+capacity]==expected
            if used+10==capacity:
                assert mem[0x740+45]==0 and bus.image[target:target+capacity]==expected and len(bus.stores)-count==capacity
            else:assert mem[0x740+45]==used+10 and len(bus.stores)==count
            emit_cases+=1
    assert emit_cases==325
    # All38,053 IDs through the assembly lookup, in random physical slots,
    # with arbitrary existing pin bits. No source IO is allowed in a probe.
    probe_cases=0;probe_differential=0
    def bucket(rid):return (rid^(rid>>4)^(rid>>8)^(rid>>12))&15
    for match_case in allocated['cases']:
        m=match_case['match'];im=bind(a.layouts/f'fight-{m:02}.bin',match_case['sha256'])
        ll=json.loads(bind(a.layouts/f'fight-{m:02}.json'));bus=CacheSPI(bytearray(im),mem)
        put('po_epoch',77);put('po_native_prepare_open',1)
        assert call('PO_NativeDirectRecords_Init',{24:0x40,25:6,22:m})[0]
        assert call('PO_NativeSourceCache_Init',{24:0x80,25:6,22:addr('po_lines')&255,23:addr('po_lines')>>8,20:0x40,21:6})[0]
        work=addr('po_lines');pixels=ll['native_source_cache']['pixels'];total=ll['packed_records']['records']
        for first in range(0,total,144):
            ids=list(range(first,min(first+144,total)));slots=list(range(144));rng.shuffle(slots)
            mem[work:work+448]=b'\xff'*448;by_id={}
            for rid,slot in zip(ids,slots):
                mem[work+slot*2:work+slot*2+2]=(rid|(32768 if rng.randrange(2) else 0)).to_bytes(2,'little')
                h=bucket(rid);mem[work+304+slot]=mem[work+288+h];mem[work+288+h]=slot;by_id[rid]=slot
            mem[0x691]=0;mem[0x692]=1;before_io=(len(bus.reads),len(bus.stores))
            rng.shuffle(ids)
            for rid in ids:
                mem[0x700:0x704]=b'\xa5'*4
                result,_=call('PO_NativeSourceCache_ProbeAsm',{24:0x80,25:6,20:rid&255,21:rid>>8,22:0,23:0,18:0,19:7})
                assert result==2 and int.from_bytes(mem[0x700:0x704],'little')==pixels+by_id[rid]*22
                assert int.from_bytes(mem[work+by_id[rid]*2:work+by_id[rid]*2+2],'little')==rid|32768
                probe_cases+=1
            assert (len(bus.reads),len(bus.stores))==before_io
        print('PASS assembly cache probes',m,total,flush=True)
    # Compare complete state/work/output with the C reference on misses,
    # invalid phases/IDs, sticky errors, corrupted links and admission faults.
    base_memory=bytes(mem);work=addr('po_lines')
    variants=[('ordinary',{}),('pin-only',{}),('null',{}),('bad-head',{}),('cycle',{})]
    variants += [('phase',{'phase':v}) for v in (0,2,3,4,5,255)]
    variants += [('bad-id',{'id':v}) for v in (total,65535,131072,0xffffffff)]
    variants += [('closed',{}),('epoch',{}),('sticky',{})]
    for label,changes in variants:
        mem[:]=base_memory;mem[0x691]=0;mem[0x692]=changes.get('phase',1)
        rid=changes.get('id',0);state_arg=0 if label=='null' else 0x680;output_arg=0 if label=='pin-only' else 0x700
        mem[0x700:0x704]=b'\xa5'*4
        if label=='closed':put('po_native_prepare_open',0)
        if label=='epoch':put('po_epoch',78)
        if label=='sticky':mem[0x691]=2
        if label=='bad-head':mem[work+288+bucket(rid)]=144
        if label=='cycle':
            mem[work+288+bucket(rid)]=0;mem[work:work+2]=b'\xff\xff';mem[work+304]=0
        initial=bytes(mem);args={24:state_arg&255,25:state_arg>>8,20:rid&255,21:rid>>8&255,22:rid>>16&255,23:rid>>24,18:output_arg&255,19:output_arg>>8}
        outcomes=[]
        for name in ('PO_NativeSourceCache_ProbeAsm','PO_NativeSourceCache_Probe'):
            mem[:]=initial;result,_=call(name,args)
            outcomes.append((result,bytes(mem[0x680:0x694]),bytes(mem[work:work+448]),bytes(mem[0x700:0x704])))
        assert outcomes[0]==outcomes[1],label;probe_differential+=1
    assert probe_cases==38053
    # Detection-only deadline test. No ISR may consume mutated cache pixels
    # after this expiry; the full frontend must establish that admission.
    bus=CacheSPI(bytearray(image),mem);put('po_epoch',77);put('po_native_prepare_open',1)
    assert call('PO_NativeDirectRecords_Init',{24:0x40,25:6,22:match})[0]
    assert call('PO_NativeSourceCache_Init',{24:0x80,25:6,22:addr('po_lines')&255,23:addr('po_lines')>>8,20:0x40,21:6})[0]
    assert call('PO_NativeDirectCommands_Init',{24:0x40,25:7,22:0x80,23:6,20:blank&255,21:blank>>8,18:0,19:8,16:120})[0]
    before_front=bytes(mem[0x584:0x588]);elapsed=0;deadline=124440;expired=False
    assert call('PO_NativeDirectCommands_Begin',{24:0x40,25:7,22:0,20:48,18:0})[0]
    completed=0
    for y in range(80,224):
        r=rows(worst[0],48,0).get(y);rid=r['rid'] if r else zero_id;x=r['x'] if r else 88
        mem[0x700:0x70b]=struct.pack('<IHHBBB',rid,blank,blank,x,88,88)
        ok,_=call('PO_NativeDirectCommands_Push',{24:0x40,25:7,22:0,23:7})
        if not ok:break
        completed+=1
    mem[0x710:0x714]=b'\xa5'*4
    if completed==144:assert not call('PO_NativeDirectCommands_Finish',{24:0x40,25:7,22:0x10,23:7})[0]
    assert expired and not call('PO_NativeDirectCommands_Publish',{24:0x40,25:7})[0]
    assert bytes(mem[0x584:0x588])==before_front and mem[0x710:0x714]==b'\xa5'*4
    deadline_result=dict(limit=deadline,clocks=elapsed,completed_input_rows=completed,published=False,detected=True)
    deadline=None
    for path in (*sources,source,Path(__file__),elf,out/'uzebox.h',library,ROOT/'tools/native_cache_spi.py',
        ROOT/'tools/native_pose_forest.py',ROOT/'tools/pack_native_packet_rows.py',ROOT/'src/PunchOutNativeDirectCommands.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=compiler,
        real_AVR_source_cache_and_ISR=True,actual_raster_workspace_reused=True,workspace_bytes=448,
        allocated_SPI_image_bytes=131072,real_kernel_command_writes=True,base_pose_graphics_only=True,
        synthetic_upper_and_crowd=True,blank_actor_entries=False,C_builds_and_publishes_commands=True,
        command_state_bytes=50,command_batch_bytes=120,rejected_publications=rejected_publications,
        assembly_emitter=True,assembly_emitter_cases=emit_cases,
        assembly_source_probe=True,assembly_source_probe_cases=probe_cases,
        assembly_source_probe_differential_cases=probe_differential,
        atomic_publication_write_observations=atomic_writes,deadline_rejection=deadline_result,
        original_ROM_gameplay_pixels_verified=False,whole_game_preparation_deadline_verified=False,
        full_target_flash_and_SRAM_fit_verified=False,maximum_preparation_stack_bytes=max_stack,
        preparation_calls=prep_calls,minimum_SPI_read_gap=minimum_gap,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
