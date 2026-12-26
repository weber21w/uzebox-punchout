#!/usr/bin/env python3
"""Replay consecutive executed-ROM displays through real AVR incremental rows.

Expected432-byte tables come from the independent legacy FG62 scalar C
resolver on the original FG62 images. No frame/oracle state enters the AVR.
"""
import argparse,ctypes as C,hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import host_compiler
from capture_native_display import unpack,metadata
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('stage','layouts','legacy','captures','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--fields',type=int,default=64);p.add_argument('--matches',type=int,nargs='+',default=list(range(14)))
    a=p.parse_args();a.output.mkdir(exist_ok=True,parents=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        bindings[str(path.resolve())]=actual;return raw
    def report(path):
        value=json.loads(bind(path));assert value['passed'],path
        for path,h in value['source_bindings'].items():bind(Path(path),h)
        return value
    stage=report(a.stage/'validation.json');assert stage['incremental_foreground'] and stage['workspace_bytes']==342
    allocated=report(a.layouts/'validation.json');captures=report(a.captures/'validation.json');assert captures['original_ROM_executed']
    assert captures['display_boundary']==0xa644 and not captures['post_entry_repairs']
    stub=a.output/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    wrapper=a.output/'reference.c';wrapper.write_text('''#include <string.h>
#include "PunchOutNativeForegroundIndex.h"
#include "PunchOutNativeRowStorage.h"
static u8 image[131072];static PO_NativeForegroundIndex state;
u8 PO_NativeRowStorage_Epoch(void){return 0;}
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 bytes){
 if(!bytes || at>=131072UL || at+bytes>131072UL || (u32)(u16)at+bytes>65536UL)return 0;
 memcpy(to,image+at,bytes);return 1;
}
u8 reference_init(const u8 *data,u8 match){memcpy(image,data,sizeof(image));return PO_NativeForegroundIndex_Init(&state,match);}
u8 reference_frame(const u8 *oam,u8 height,u8 low,u8 high,u8 match,u8 scroll,u8 *out){
 PO_NativeRowSource source={oam,80,height,low,high,match,scroll};u8 key[249];
 for(u8 y=80;y<224;++y){
  source.y=y;u16 n=PO_NativeForeground_Key(&source,key,249);if(n==65535)return 0;
  PO_NativeForegroundSelection row={state.zero,88};
  if(n && !PO_NativeForegroundIndex_Find(&state,key,n,y&7,&row))return 0;
  *out++=row.record;*out++=row.record>>8;*out++=row.x;
 }
 return 1;
}
''')
    ref_sources=[ROOT/'src/PunchOutNativeForegroundIndex.c',ROOT/'src/PunchOutNativeForeground.c',wrapper]
    library=a.output/'reference.so'
    subprocess.run([host_compiler(),'-std=c99','-O2','-shared','-fPIC','-I'+str(a.output),'-I'+str(ROOT/'src'),*map(str,ref_sources),'-o',str(library)],check=True)
    lib=C.CDLL(str(library.resolve()));ptr=C.POINTER(C.c_ubyte)
    init=lib.reference_init;init.argtypes=[ptr,C.c_ubyte];init.restype=C.c_ubyte
    frame_ref=lib.reference_frame;frame_ref.argtypes=[ptr,*([C.c_ubyte]*5),ptr];frame_ref.restype=C.c_ubyte
    ref_out=(C.c_ubyte*432)();ref_oam=(C.c_ubyte*256)()
    program,symbols=load(a.stage/'rows.elf');flash=bind(a.stage/'rows.bin').ljust(65536,b'\0');bind(a.stage/'rows.elf')
    state,source,frame,oam,work=0x640,0x680,0x700,0x800,0x920;epoch=symbols['po_epoch']&65535;opened=symbols['po_native_prepare_open']&65535
    args={24:state&255,25:state>>8,22:source&255,23:source>>8,20:work&255,21:work>>8,18:342&255,19:342>>8,16:frame&255,17:frame>>8}
    rng=random.Random(0x4696802);maximum_stack=0;minimum_read=minimum_write=999999;mem=bytearray(65536);bus=None;fallbacks=0;oracle_queries=0;cases=[]
    def call(name,params):
        nonlocal maximum_stack,minimum_read,minimum_write
        registers={i:rng.randrange(256) for i in (*range(2,18),28,29)};registers.update(params);saved=dict(registers);final={}
        _,clock,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=registers,registers_out=final,flash=flash,hardware_stack=True,
            io_read=bus.read,io_write=bus.write,max_steps=5000000)
        assert final[1]==0 and all(final[i]==saved[i] for i in (*range(2,18),28,29))
        assert mem[0x5d]|mem[0x5e]<<8==4351 and bus.port&16 and bus.pending is None
        assert all(0x20<=at<0x60 or state<=at<state+22 or frame<=at<frame+6 or work<=at<work+342 or 0xd00<=at<4352 for at in writes)
        stack=[at for at in writes if at>=0xd00];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        minimum_read=min(minimum_read,bus.minimum_read_gap);minimum_write=min(minimum_write,bus.minimum_payload_write_gap)
        return final[24],clock
    for match in a.matches:
        image=bind(a.layouts/f'fight-{match:02}.bin');layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        original=bind(a.legacy/f'fight-{match:02}.bin');ref_image=(C.c_ubyte*131072).from_buffer_copy(original);assert init(ref_image,match)
        cache=layout['native_foreground_cache'];pose=layout['fixed_addresses']['pose_cache'];expected_cache={}
        for capture in [c for c in captures['cases'] if c['match']==match]:
            snapshots=unpack(a.captures/capture['snapshot_file']);bind(a.captures/capture['snapshot_file'],capture['sha256'])
            mem=bytearray(65536);mem[0x5d:0x5f]=(4351).to_bytes(2,'little');mem[0x22]=0xb5;mem[epoch]=77;mem[opened]=1;bus=CacheSPI(bytearray(image),mem)
            assert call('PO_NativeForegroundFixed_Init',{24:state&255,25:state>>8,22:match})[0]
            previous=None;fields=[]
            for tick,index in enumerate(capture['fields'][:a.fields]):
                snapshot=snapshots[index];m=metadata(snapshot);height=16 if m['control']&32 else 8;current=snapshot[2048:2304]
                config=bytes((height,m['low_fe'],m['high_fe'],match,m['bottom_scroll']));identity=current[12:]+config
                if identity not in expected_cache:
                    ref_oam[:]=current;assert frame_ref(ref_oam,*config,ref_out),(match,tick,'legacy scalar unknown')
                    expected_cache[identity]=bytes(ref_out);oracle_queries+=1
                expected=expected_cache[identity]
                mem[oam:oam+256]=current;mem[source:source+8]=oam.to_bytes(2,'little')+bytes((80,))+config
                mem[epoch]=(77+tick*3)&255;mem[opened]=1;mem[work-1:work+343]=b'\xa5'+b'\xcc'*342+b'\xa5';mem[frame+5]=0
                before_mem=bytes(mem);before_image=bytes(bus.image);stores=len(bus.stores)
                ok,clock=call('PO_NativeForegroundRows_Fill',args)
                assert ok and mem[frame+5]==1 and mem[frame+4]==mem[epoch] and bus.image[cache['valid']]==1,(match,capture['profile'],tick,'not ready',mem[state+21])
                assert bytes(bus.image[pose:pose+432])==expected,(match,capture['profile'],tick,'table differs',[(i,a,b) for i,(a,b) in enumerate(zip(bus.image[pose:pose+432],expected)) if a!=b][:16])
                assert call('PO_NativeForegroundRows_Ready',{24:frame&255,25:frame>>8})[0]
                dirty=set()
                if previous is None:dirty=set(range(80,224))
                elif config[0]!=previous[1][0] or config[3]!=previous[1][3]:dirty=set(range(80,224))
                else:
                    for at in range(12,256,4):
                        if current[at:at+4]!=previous[0][at:at+4]:
                            for drawing in (current,previous[0]):
                                if 9<=drawing[at+3]<240:dirty.update(range(max(80,drawing[at]+1),min(224,drawing[at]+1+height)))
                        bank=2 if height==16 and current[at+1]&1 else 1
                        if config[bank]!=previous[1][bank] and 9<=current[at+3]<240:
                            dirty.update(range(max(80,current[at]+1),min(224,current[at]+1+height)))
                    if len(dirty)>64:dirty=set(range(80,224))
                changed=previous is None or identity!=previous[0][12:]+previous[1]
                table_addresses={pose+(y-80)*3+i for y in dirty for i in range(3)}
                actual_addresses={at for at,value in bus.stores[stores:] if pose<=at<pose+432}
                assert actual_addresses==table_addresses,(match,capture['profile'],tick,'dirty coverage differs',sorted(actual_addresses^table_addresses))
                allowed=table_addresses|{cache['valid']}|set(range(cache['inline_address'],cache['inline_address']+200))|set(range(cache['tail_address'],cache['tail_address']+49))
                assert all(at in allowed for at,value in bus.stores[stores:])
                assert all(a==b or at in allowed for at,(a,b) in enumerate(zip(before_image,bus.image)))
                assert len(bus.stores)-stores==len(dirty)*3+(251 if changed else 0)
                assert mem[work-1]==mem[work+342]==165 and mem[oam:oam+256]==current,(match,capture['profile'],tick,mem[work-1],mem[work+342],len(mem),[(i,x,y) for i,(x,y) in enumerate(zip(mem[oam:oam+256],current)) if x!=y][:8])
                snapshot_bytes=bytes(bus.image[cache['inline_address']:cache['inline_address']+200]+bus.image[cache['tail_address']:cache['tail_address']+49]);assert snapshot_bytes==identity
                field=dict(field=tick,snapshot=index,clocks=clock,patched_rows=len(dirty),input_changed=changed,full_cold=previous is None)
                if tick in (0,1,7,31,63):
                    candidate_mem,candidate_image=bytes(mem),bytes(bus.image)
                    mem[:]=before_mem;bus=CacheSPI(bytearray(before_image),mem);small_args=dict(args);small_args[18]=324&255;small_args[19]=324>>8
                    good,full_clock=call('PO_NativeForegroundRows_Fill',small_args)
                    assert good and bytes(bus.image[pose:pose+432])==expected and mem[frame+5]==1
                    field['full_fallback_clocks']=full_clock;fallbacks+=1
                    mem[:]=candidate_mem;bus=CacheSPI(bytearray(candidate_image),mem)
                previous=(bytes(current),config);fields.append(field)
            item=dict(match=match,profile=capture['profile'],fields=fields);cases.append(item)
            print('PASS delta sequence',match,capture['profile'],len(fields),'changed',sum(f['input_changed'] for f in fields),'worst',max(f['clocks'] for f in fields),'rows',sum(f['patched_rows'] for f in fields),flush=True)
    for path in [Path(__file__),*ref_sources,library,stub,ROOT/'src/PunchOutNativeForegroundIndex.h',ROOT/'src/PunchOutNativeForegroundRows.c',ROOT/'tools/native_cache_spi.py',ROOT/'tools/capture_native_display.py',ROOT/'tools/pose_avr_test_cpu.py']:bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    fields=[f for c in cases for f in c['fields']]
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,compiler=stage['compiler'],profiles=len(a.matches),fields=len(fields),cases=cases,
        original_ROM_display_inputs=True,expected_from_legacy_FG62_scalar=True,unique_scalar_tables=oracle_queries,full_fallback_comparisons=fallbacks,
        all432_bytes_compared_per_field=True,exact_changed_row_write_set_verified=True,unchanged_SPI_and_OAM_verified=True,IRQ_work_overwrite_and_epoch_wrap=True,
        new_SPI_allocation_bytes=0,new_static_SRAM_bytes=0,workspace_bytes=342,maximum_component_stack_bytes=maximum_stack,minimum_SPI_read_gap=minimum_read,minimum_payload_write_gap=minimum_write,
        changed_fields=sum(f['input_changed'] for f in fields),patched_rows=sum(f['patched_rows'] for f in fields),maximum_clocks=max(f['clocks'] for f in fields),
        whole_game_preparation_deadline_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
