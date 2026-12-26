#!/usr/bin/env python3
"""Execute the joined row producer on AVR instructions and real kernel SPI."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import tool
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load, run

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--host',type=Path,default=ROOT/'build/native-fight-rows-host-v70')
    p.add_argument('--captures',type=Path,default=ROOT/'build/native-roster-display-v54')
    p.add_argument('--layouts',type=Path,default=ROOT/'build/native-foreground-cache-allocated-v67')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or expected==h,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    host=json.loads(bind(a.host/'validation.json'));assert host['passed'] and host['coverage_audit']
    for path,h in host['source_bindings'].items():bind(Path(path),h)
    fixtures=json.loads(bind(a.host/'fixtures.json'))
    # Also run each complete Sandman input field without interleaving the
    # other color setting. These are attempts: unresolved rows stay rejected.
    execution_fixtures=fixtures+[
        dict(c,sweep=1+tired) for tired in (0,1) for c in fixtures
        if c['match']==11 and c['profile']=='pressure' and c['tired']==tired]
    stub=out/'uzebox.h';stub.write_text((a.host/'uzebox.h').read_text())
    shim=out/'io.c';shim.write_text('''#include <uzebox.h>
volatile u8 po_epoch,po_opponent,po_error,po_native_prepare_open;
u8 PO_NativeSourceCache_IsOpen(void){return po_native_prepare_open;}
''')
    sources=[ROOT/'src'/name for name in (
        'NativeFightRows.c','NativeMapperBackground.c','NativeMapperSprites.s',
        'PunchOutNativeGlyph.c','PunchOutNativeGlyphBand.c','PunchOutNativeGlyphState.c',
        'PunchOutNativeGlyphExtend.c','PlayableNativeGlyphExtend.c','PlayableStorage.c',
        'PunchOutNativeTiles.c','PunchOutNativeRow.c','PunchOutNativeRowStorage.c',
        'PunchOutNativeRowLookup.c','PunchOutNativeRowExtended.c','PunchOutNativeRowPredict.c',
        'NativePairCommands.c','PlayableNativeRows.c')]
    sources += [ROOT/'kernel/spiram.s',shim]
    compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0];compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        header=out/'compat.h';header.write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n')
        compat=['-include',str(header)];bind(header)
    flags=['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections',
        '-DPO_NATIVE_TILE_STORAGE=1','-DPO_NATIVE_ROW_STORAGE=1','-DPO_T3_CROWD_SLOT_BYTES=704',
        '-DPO_ROM_MAC_MOTION=1','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')]
    objects=[]
    for path in sources:
        bind(path);obj=out/(path.stem+'.o');objects.append(obj)
        extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True)
    elf,binary=out/'rows.elf',out/'rows.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-flto','-nostdlib',
        '-Wl,--gc-sections,--relax,-e,PO_NativeFightRows_Build,-u,PO_NativeDirectMetadata_Init,-u,PO_TableReset',
        *map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');rng=random.Random(0x4697003)
    mem=bytearray(65536);state,source,oam_at,work,output=0x640,0x680,0x900,0xa20,0x700
    cache=work+400;positions=shadow_addresses();group=None;bus=None;image_before=None;observed=[]
    maxstack=maximum=accepted=rejected=0;fault=None;fault_seen=False;minimum_gap=999999
    data_start=symbols['__data_start']&65535;bss_end=symbols['__bss_end']&65535
    def put(name,value):mem[symbols[name]&65535]=value
    def read(at,clock):
        nonlocal fault_seen
        value=bus.read(at,clock)
        if fault and not fault_seen and at==0x4e:
            fault_seen=True
            if fault=='epoch':put('po_epoch',(mem[symbols['po_epoch']&65535]+1)&255)
            else:put('po_native_prepare_open',0)
        return value
    def call(name,args):
        nonlocal maxstack,maximum,minimum_gap
        regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);saved=dict(regs);final={}
        _,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,flash=flash,
            hardware_stack=True,io_read=read,io_write=bus.write,max_steps=2000000)
        assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29))
        assert mem[0x5d]|mem[0x5e]<<8==4351 and not mem[symbols['po_error']&65535]
        allowed=set(range(0x20,0x60))|set(range(data_start,bss_end))|set(range(state,state+28))|set(range(work,work+448))|set(range(output,output+11))|set(range(0xf00,4352))
        assert set(writes)<=allowed,(name,set(writes)-allowed)
        assert bus.port&16 and bus.pending is None and not bus.stores
        stack=[at for at in writes if at>=0xf00];maxstack=max(maxstack,4352-min(stack) if stack else 0)
        maximum=max(maximum,clocks);minimum_gap=min(minimum_gap,bus.minimum_read_gap)
        return final[24],clocks
    def init_reader():
        mem[state-1:state+29]=b'\xa5'*30
        assert call('PO_NativeDirectMetadata_Init',{24:state&255,25:state>>8,22:cache&255,23:cache>>8})[0]
    def arguments(c):
        return {24:state&255,25:state>>8,22:source&255,23:source>>8,20:c['top'],18:c['tired'],
            16:c['fallback_id']&255,17:c['fallback_id']>>8,14:c['fallback_x'],12:work&255,13:work>>8,
            10:448&255,11:448>>8,8:output&255,9:output>>8}
    for c in execution_fixtures:
        key=c['match'],c['snapshot_file'],c['snapshot'],c.get('sweep',0)
        if key!=group:
            if group is not None:assert bytes(bus.image)==image_before
            group=key;mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5
            end=symbols['__data_end']&65535
            if end>data_start:mem[data_start:end]=flash[symbols['__data_load_start']:symbols['__data_load_end']]
            path=a.captures/c['snapshot_file'];snap=unpack(path)[c['snapshot']];bind(path)
            raw=bytearray(bind(a.layouts/f'fight-{c["match"]:02}.bin'));raw[7962:8173]=bytes(snap[at-8192] for at in positions)
            bus=CacheSPI(raw,mem);image_before=bytes(raw);mem[oam_at:oam_at+256]=snap[2048:2304]
            put('po_opponent',c['match']);put('po_epoch',77);put('po_native_prepare_open',1)
            mem[work-1:work+449]=b'\xa5'*450;call('PO_TableReset',{});init_reader()
        original_source=struct.pack('<H6B',oam_at,c['y'],c['height'],c['low_fe'],c['high_fe'],c['match'],c['bottom'])
        mem[source:source+8]=original_source;original_oam=bytes(mem[oam_at:oam_at+256]);mem[output-1:output+12]=b'\xa5'*13
        reads_before=len(bus.reads)
        ok,clocks=call('PO_NativeFightRows_Build',arguments(c));assert bool(ok)==(c['output'] is not None),(c,'result',ok)
        assert mem[output:output+11]==(bytes.fromhex(c['output']) if ok else b'\xa5'*11),(c,'output')
        assert mem[work+341:work+348]==bytes.fromhex(c['key'])
        assert mem[source:source+8]==original_source and mem[oam_at:oam_at+256]==original_oam
        assert mem[output-1]==mem[output+11]==mem[work-1]==mem[work+448]==mem[state-1]==mem[state+28]==165
        accepted+=bool(ok);rejected+=not ok;observed.append(dict(match=c['match'],profile=c['profile'],y=c['y'],tired=c['tired'],
            sweep=c.get('sweep',0),accepted=bool(ok),clocks=clocks,SPI_payload_bytes=len(bus.reads)-reads_before))
        if len(observed)%64==0:print('PASS AVR joined rows',len(observed),flush=True)
    assert bytes(bus.image)==image_before
    # Transfer faults are detected by the row entry even if an inner table
    # reader successfully retries a transient epoch change.
    faults=0
    for event in ('epoch','close'):
        fault=None;put('po_epoch',77);put('po_native_prepare_open',1);call('PO_TableReset',{});init_reader()
        c=dict(execution_fixtures[-1],y=95);mem[source:source+8]=struct.pack('<H6B',oam_at,95,c['height'],c['low_fe'],c['high_fe'],c['match'],c['bottom'])
        mem[output:output+11]=b'\xa5'*11;fault=event;fault_seen=False
        ok,_=call('PO_NativeFightRows_Build',arguments(c));assert fault_seen and not ok and mem[output:output+11]==b'\xa5'*11
        fault=None;faults+=1
    # Invalid input and closed entry never write the caller's result.
    invalid=0;put('po_epoch',77);put('po_native_prepare_open',1)
    c=execution_fixtures[-1];base=struct.pack('<H6B',oam_at,c['y'],c['height'],c['low_fe'],c['high_fe'],c['match'],c['bottom'])
    tests=[('source',2,79),('source',2,224),('source',3,7),('source',4,32),('source',5,4),('source',6,(c['match']+1)%14),('arg',18,2),('arg',10,347),('null',24,0),('null',22,0),('null',12,0),('null',8,0),('closed',0,0)]
    for kind,at,value in tests:
        mem[source:source+8]=base;args=arguments(c);put('po_native_prepare_open',1)
        if kind=='source':mem[source+at]=value
        elif kind=='arg':args[at]=value&255;args[at+1]=value>>8 if at==10 else args.get(at+1,0)
        elif kind=='null':args[at]=args[at+1]=0
        else:put('po_native_prepare_open',0)
        mem[output:output+11]=b'\xa5'*11;ok,_=call('PO_NativeFightRows_Build',args)
        assert not ok and mem[output:output+11]==b'\xa5'*11,(kind,at,value);invalid+=1
    for path in (Path(__file__),ROOT/'tools/pose_avr_test_cpu.py',ROOT/'tools/native_cache_spi.py',stub,elf,binary):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    attempts=[]
    for sweep in (1,2):
        field=[c for c in observed if c['sweep']==sweep];assert len(field)==144
        reads=sum(c['SPI_payload_bytes'] for c in field)
        attempts.append(dict(match=11,tired=sweep-1,attempted_rows=144,accepted_rows=sum(c['accepted'] for c in field),
            clocks=sum(c['clocks'] for c in field),SPI_payload_bytes=reads,SPI_hardware_payload_lower_bound_clocks=reads*16,
            complete_field_prepared=False))
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=compiler,
        real_kernel_SPI_and_sparse_table_reads=True,assembly_sprite_mapper=True,profiles=14,
        rows=len(observed),accepted_rows=accepted,rejected_rows=rejected,host_semantic_bytes_and_rejections_identical=True,
        transfer_faults=faults,invalid_inputs=invalid,unchanged_SPI_image_and_OAM=True,
        ABI_and_memory_guards=True,workspace_bytes=348,reader_cache_in_shared448=True,
        new_static_SRAM_in_producer=0,new_SPI_allocation_bytes=0,minimum_SPI_read_gap=minimum_gap,
        maximum_component_stack_bytes=maxstack,maximum_row_call_clocks=maximum,linked_component_text_bytes=binary.stat().st_size,
        complete_native_row_coverage=False,final_composited_pixels_verified=False,
        field469_verified=False,whole_bout_pacing_verified=False,whole_game_deadline_verified=False,
        Sandman_single_color_field_attempts=attempts,cases=observed,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS AVR joined rows',len(observed),'accepted',accepted,'rejected',rejected,'stack',maxstack,'max clocks',maximum,flush=True)


if __name__=='__main__':main()
