#!/usr/bin/env python3
"""Run interval source preparation on AVR with real SPI writes/admission."""
import argparse,hashlib,json,random,struct,subprocess
from pathlib import Path
from avr_tools import tool
from capture_native_display import unpack,metadata
from native_cache_spi import CacheSPI
from pose_avr_test_cpu import load,run
from test_native_foreground_events import expected as events

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('layouts','captures','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or h==expected,path
        bindings[str(path.resolve())]=h;return raw
    manifests=[]
    for folder in (a.layouts,a.captures):
        v=json.loads(bind(folder/'validation.json'));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        manifests.append(v)
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n')
    shim=out/'rows.c';shim.write_text('''#include "PunchOutNativeForegroundRows.h"
#include "PunchOutNativeSourceCache.h"
volatile u8 po_epoch,po_native_prepare_open;
extern u16 PO_NativeForeground_KeyReference(const PO_NativeRowSource*,u8*,u16);
_Static_assert(sizeof(PO_NativeForegroundRows)==6,"Foreground frame ABI");
u8 per_line(PO_NativeForegroundIndex *s,const PO_NativeRowSource *from,u8 *work,PO_NativeForegroundRows *frame){
 PO_NativeRowSource row=*from;u8 *batch=work+300;
 for(u8 y=80;y<224;++y){
  row.y=y;u16 n=PO_NativeForeground_KeyReference(&row,work,249);if(n==65535)return 0;
  PO_NativeForegroundSelection value;if(n){if(!PO_NativeForegroundIndex_Find(s,work,n,y&7,&value))return 0;}
  else{value.record=s->zero;value.x=88;}
  u8 *p=batch+(y&7)*3;*p++=value.record;*p++=value.record>>8;*p=value.x;
  if((y&7)==7 && !PO_NativeSourceCache_Write(frame->address+(u16)(y-87)*3,batch,24))return 0;
 }
 return 1;
}
''')
    names=['PunchOutNativeForegroundIndex.c','PunchOutNativeForegroundVector.c','PunchOutNativeForegroundVectorDecode.c',
        'PunchOutNativeForegroundRows.c','PunchOutNativeForeground.c','PunchOutNativeForegroundEvents.c',
        'NativeForegroundKey.s','NativeForegroundEvents.s','NativeForegroundVectorDecode.s','NativeForegroundVectorABI.c',
        'NativeForegroundKeyABI.c','PlayableNativeRows.c','PlayableNativeSourceCache.c','NativeSourceWrite22.s']
    sources=[ROOT/'src'/n for n in names]+[ROOT/'kernel/spiram.s',shim]
    for path in [Path(__file__),*sources,ROOT/'src/PunchOutNativeForegroundRows.h',ROOT/'src/PunchOutNativeForegroundVector.h',
                 ROOT/'src/PunchOutNativeForegroundEvents.h',ROOT/'src/PunchOutNativeForeground.h']:bind(path)
    compat=[]
    if int(subprocess.check_output([tool('avr-gcc'),'-dumpversion'],text=True).split('.')[0])>=16:
        (out/'compat.h').write_text('#include <stdint.h>\ntypedef __int24 int24_t;typedef __uint24 uint24_t;\n');compat=['-include',str(out/'compat.h')];bind(out/'compat.h')
    flags=['-mmcu=atmega644','-Os','-flto','-ffunction-sections','-fdata-sections','-I'+str(out),'-I'+str(ROOT/'src'),'-I'+str(ROOT/'kernel')];objects=[]
    renames={'PunchOutNativeForeground.c':'PO_NativeForeground_Key','PunchOutNativeForegroundEvents.c':'PO_NativeForeground_Events','PunchOutNativeForegroundVectorDecode.c':'PO_NativeForegroundVector_Decode'}
    for path in sources:
        obj=out/(path.stem+'.o');extra=['-x','assembler-with-cpp'] if path.suffix=='.s' else compat
        if path.name in renames:extra=[*extra,'-D'+renames[path.name]+'='+renames[path.name]+'Reference']
        subprocess.run([tool('avr-gcc'),*flags,*extra,'-c',str(path),'-o',str(obj)],check=True);objects.append(obj)
    roots=['PO_NativeForegroundIndex_Init','PO_NativeForegroundRows_Fill','PO_NativeForegroundRows_Ready','per_line']
    elf,binary=out/'rows.elf',out/'rows.bin'
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-flto','-Wl,--gc-sections,--relax',
        *['-Wl,-u,'+n for n in roots],*map(str,objects),'-lc','-lgcc','-o',str(elf)],check=True)
    subprocess.run([tool('avr-objcopy'),'-O','binary',str(elf),str(binary)],check=True)
    program,symbols=load(elf);flash=binary.read_bytes().ljust(65536,b'\0');mem=bytearray(65536);mem[0x22]=0xb5
    state,source,frame,oam,work=0x640,0x680,0x700,0x800,0x900;rng=random.Random(0x4696302)
    epoch=symbols['po_epoch']&65535;opened=symbols['po_native_prepare_open']&65535
    maximum_stack=0;minimum_gap=minimum_write_gap=999999;expire=None;expired=False;bus=None
    def call(name,args):
        nonlocal maximum_stack,minimum_gap,minimum_write_gap,expired
        mem[0x5d:0x5f]=(4351).to_bytes(2,'little');regs={i:rng.randrange(256) for i in (*range(2,18),28,29)};regs.update(args);saved={i:regs[i] for i in (*range(2,18),28,29)};final={}
        def instruction(pc,c,r,m):
            nonlocal expired
            if expire is not None and not expired and c>=expire:
                expired=True;m[opened]=0;m[epoch]=(m[epoch]+1)&255;m[work:work+324]=b'\xcc'*324
        value,clocks,_,writes,_=run(program,symbols[name],mem,0,0,0,0,registers=regs,registers_out=final,
            flash=flash,hardware_stack=True,io_read=bus.read,io_write=bus.write,instruction_hook=instruction,max_steps=5000000)
        assert final[1]==0 and all(final[i]==v for i,v in saved.items()) and mem[0x5d]|mem[0x5e]<<8==4351
        assert all(0x20<=at<0x60 or state<=at<state+22 or frame<=at<frame+6 or work<=at<work+324 or 0xd00<=at<=4351 for at in writes),(name,[hex(at) for at in writes if at>=0x100 and not(state<=at<state+22 or frame<=at<frame+6 or work<=at<work+324 or at>=0xd00)])
        stack=[at for at in writes if at>=0xd00];maximum_stack=max(maximum_stack,4352-min(stack) if stack else 0)
        minimum_gap=min(minimum_gap,bus.minimum_read_gap);minimum_write_gap=min(minimum_write_gap,bus.minimum_payload_write_gap)
        assert bus.port&16 and bus.pending is None
        return value,clocks
    def prepare(image,match,snapshot):
        nonlocal bus
        bus=CacheSPI(bytearray(image),mem);mem[epoch]=77;mem[opened]=1;mem[state-1:state+23]=b'\xa5'*24
        assert call('PO_NativeForegroundIndex_Init',{24:state&255,25:state>>8,22:match})[0]
        m=metadata(snapshot);height=16 if m['control']&32 else 8
        mem[oam:oam+256]=snapshot[2048:2304]
        mem[source:source+8]=oam.to_bytes(2,'little')+bytes((80,height,m['low_fe'],m['high_fe'],match,m['bottom_scroll']))
        mem[work-1:work+325]=b'\xa5'*326;mem[frame-1:frame+7]=b'\xa5'*8
    args={24:state&255,25:state>>8,22:source&255,23:source>>8,20:work&255,21:work>>8,18:324&255,19:324>>8,16:frame&255,17:frame>>8}
    cases=[];fixtures=[];baselines=[]
    for case in manifests[0]['cases']:
        match=case['match'];image=bind(a.layouts/f'fight-{match:02}.bin',case['sha256']);layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        captured=next(c for c in manifests[1]['cases'] if c['match']==match and c['profile']=='pressure')
        path=a.captures/captured['snapshot_file'];bind(path,captured['sha256']);snapshots=unpack(path)
        worst=max(range(len(snapshots)),key=lambda i:sum(b.bit_count() for b in events(snapshots[i][2048:2304],16 if metadata(snapshots[i])['control']&32 else 8)))
        for index in sorted({0,worst}):
            snapshot=snapshots[index];prepare(image,match,snapshot);saved_oam=bytes(mem[oam:oam+256]);before=bytes(bus.image);stores=len(bus.stores)
            ok,clocks=call('PO_NativeForegroundRows_Fill',args);assert ok and mem[frame+5]==1,(match,index,mem[state+21])
            assert call('PO_NativeForegroundRows_Ready',{24:frame&255,25:frame>>8})[0]
            at=int.from_bytes(mem[frame:frame+4],'little');assert at==layout['fixed_addresses']['pose_cache']
            expected=bytes(bus.image[at:at+432]);assert len(bus.stores)-stores==432
            assert all(at<=p<at+432 for p,v in bus.stores[stores:])
            assert all(x==y or at<=i<at+432 for i,(x,y) in enumerate(zip(before,bus.image)))
            assert bytes(mem[oam:oam+256])==saved_oam and mem[work-1]==mem[work+324]==mem[frame-1]==mem[frame+6]==165
            mem[epoch]=78;assert not call('PO_NativeForegroundRows_Ready',{24:frame&255,25:frame>>8})[0];mem[epoch]=77
            row=dict(match=match,snapshot=index,clocks=clocks,rows=144,staged_bytes=432);cases.append(row)
            if match in (0,11,12):
                prepare(image,match,snapshot);mem[frame:frame+6]=at.to_bytes(4,'little')+bytes((77,0))
                ok,c=call('per_line',{24:state&255,25:state>>8,22:source&255,23:source>>8,20:work&255,21:work>>8,18:frame&255,19:frame>>8})
                assert ok and bytes(bus.image[at:at+432])==expected
                assert clocks<c;baselines.append(dict(match=match,snapshot=index,interval_clocks=clocks,per_line_clocks=c))
            fixtures.append((image,match,snapshot,at))
            print('PASS AVR interval rows',row,flush=True)
    # Logical deadline + IRQ workspace overwrite: private partial data only,
    # and the validity token must prevent consumption/publication.
    image,match,snapshot,at=next(v for v in fixtures if v[1]==11)
    prepare(image,match,snapshot);expire=124440;expired=False;before=bytes(bus.image);stores=len(bus.stores)
    ok,c=call('PO_NativeForegroundRows_Fill',args);assert expired and not ok and mem[frame+5]==0 and mem[state+21]==3
    assert not call('PO_NativeForegroundRows_Ready',{24:frame&255,25:frame>>8})[0]
    assert all(at<=p<at+432 for p,v in bus.stores[stores:])
    assert all(x==y or at<=i<at+432 for i,(x,y) in enumerate(zip(before,bus.image)))
    deadline=dict(limit=expire,clocks=c,detected=True,private_bytes_written=len(bus.stores)-stores,ready=False)
    expire=None
    # Validate caller/frame guards and reject corrupt private staging addresses.
    malformed=0
    for offset,raw in ((0,b'BAD!'),(4,b'\0'),(5,b'\0'),(6,b'\x09'),(23,(65530).to_bytes(3,'little')),
                       (23,int.from_bytes(image[31232+38:31232+41],'little').to_bytes(3,'little'))):
        bad=bytearray(image);bad[31232+offset:31232+offset+len(raw)]=raw;prepare(bad,match,snapshot);stores=len(bus.stores)
        assert not call('PO_NativeForegroundRows_Fill',args)[0] and mem[frame+5]==0 and len(bus.stores)==stores
        malformed+=1
    for path in (stub,shim,elf,binary,ROOT/'tools/native_cache_spi.py',ROOT/'tools/pose_avr_test_cpu.py',ROOT/'src/PunchOutNativeForegroundIndex.h'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        compiler=subprocess.check_output([tool('avr-gcc'),'--version'],text=True).splitlines()[0],
        real_AVR_interval_preparation=True,assembly_key_events_vector_decoder=True,lookup_and_coordinator_still_C=True,
        profiles=14,cases=cases,baselines=baselines,workspace_bytes=324,frame_token_bytes=6,
        new_static_SRAM_bytes=0,minimum_SPI_read_gap=minimum_gap,minimum_payload_write_gap=minimum_write_gap,
        maximum_component_stack_bytes=maximum_stack,deadline_rejection=deadline,malformed_staging_rejections=malformed,
        active_raster_storage_unchanged=True,whole_game_preparation_deadline_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':main()
