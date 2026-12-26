#!/usr/bin/env python3
"""Exhaust C ID-to-command preparation, skew, retained sources and faults."""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess

from avr_tools import host_compiler
from pack_native_packet_rows import restore
from test_native_direct_hybrid import window

ROOT=Path(__file__).resolve().parents[1]

class Row(C.Structure):
    _fields_=[('id',C.c_uint32),('a',C.c_uint16),('b',C.c_uint16),('x',C.c_ubyte),('ax',C.c_ubyte),('bx',C.c_ubyte)]
class Program(C.Structure):
    _fields_=[('normal',C.c_uint32),('tired',C.c_uint32),('a',C.c_uint16),('b',C.c_uint16),*[(n,C.c_ubyte) for n in ('ax','bx','sx','flags')]]
class View(C.Structure):
    _fields_=[('blank',C.c_uint16),*[(n,C.c_ubyte) for n in ('origin','scroll','tired')]]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    allocated=json.loads(bind(a.layouts/'validation.json'));assert allocated['passed']
    for path,digest in allocated['source_bindings'].items():bind(Path(path),digest)
    fixtures=[]
    for case in allocated['cases']:
        match=case['match'];image=bind(a.layouts/f'fight-{match:02}.bin',case['sha256'])
        layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'));packet=bytearray(layout['packed_records']['bytes'])
        for part in layout['packed_records']['segments']:packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
        fixtures.append((match,image,layout,[restore(packet,i) for i in range(layout['packed_records']['records'])]))
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;\n')
    shim=out/'commands.c';shim.write_text('''#include <string.h>
#include "PunchOutNativeDirectCommands.h"
u8 image[131072],po_epoch,po_native_prepare_open=1,mode,fault_write;
unsigned reads,writes,fault_at,partial,faults;
u8 read_sizes[1024],write_sizes[1024];u32 read_addresses[1024],write_addresses[1024];
static u8 transfer(u32 at,u8 *to,const u8 *from,u8 n){
 if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return 0;
 unsigned call=from?++writes:++reads;
 if(call<=1024){if(from){write_sizes[call-1]=n;write_addresses[call-1]=at;}else{read_sizes[call-1]=n;read_addresses[call-1]=at;}}
 u8 bad=mode && call==fault_at && (!!from==!!fault_write);
 u8 count=bad && partial<n?partial:n;
 if(from)memcpy(image+at,from,count);else memcpy(to,image+at,count);
 if(bad){++faults;if(mode==2)++po_epoch;if(mode==3)po_native_prepare_open=0;return mode!=1;}
 return 1;
}
u8 PO_NativeSourceCache_IsOpen(void){return po_native_prepare_open;}
u8 PO_NativeSourceCache_Epoch(void){return po_epoch;}
u8 PO_NativeRowStorage_Epoch(void){return po_epoch;}
u8 PO_NativeSourceCache_Read(u32 at,u8 *to,u8 n){return transfer(at,to,0,n);}
u8 PO_NativeSourceCache_Write(u32 at,const u8 *from,u8 n){return transfer(at,0,from,n);}
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 n){return transfer(at,to,0,n);}
u8 command_phase(PO_NativeDirectCommands *s){return s->phase;}
u8 command_error(PO_NativeDirectCommands *s){return s->error;}
unsigned command_size(void){return sizeof(PO_NativeDirectCommands);}
''')
    sources=[ROOT/'src'/n for n in ('PunchOutNativeDirectCommands.c','PunchOutNativeDirectRaster.c',
        'PunchOutNativeSourceCache.c','PunchOutNativeDirectRecords.c','PunchOutNativePacket.c')]
    library=out/'commands.so'
    subprocess.run([host_compiler(),'-O2','-Wall','-Wextra','-shared','-fPIC','-I'+str(out),'-I'+str(ROOT/'src'),*map(str,sources),str(shim),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));memory=(C.c_ubyte*131072).in_dll(lib,'image')
    direct=lib.PO_NativeDirectRecords_Init;direct.argtypes=[C.c_void_p,C.c_ubyte]
    cache_init=lib.PO_NativeSourceCache_Init;cache_init.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p]
    init=lib.PO_NativeDirectCommands_Init;init.argtypes=[C.c_void_p,C.c_void_p,C.c_uint16,C.c_void_p,C.c_ubyte]
    begin=lib.PO_NativeDirectCommands_Begin;begin.argtypes=[C.c_void_p,C.c_ubyte,C.c_ubyte,C.c_ubyte]
    push=lib.PO_NativeDirectCommands_Push;push.argtypes=[C.c_void_p,C.POINTER(Row)]
    finish=lib.PO_NativeDirectCommands_Finish;finish.argtypes=[C.c_void_p,C.c_void_p]
    convert=lib.PO_NativeDirectCommands_Row;convert.argtypes=[C.POINTER(Program),C.POINTER(View),C.c_uint32,C.c_ubyte,C.c_void_p]
    for fn in (direct,cache_init,init,begin,push,finish,convert):fn.restype=C.c_ubyte
    phase=lib.command_phase;phase.argtypes=[C.c_void_p];phase.restype=C.c_ubyte
    state_size=lib.command_size();assert state_size==64
    counters={n:C.c_uint.in_dll(lib,n) for n in ('reads','writes','fault_at','partial','faults')}
    controls={n:C.c_ubyte.in_dll(lib,n) for n in ('po_epoch','po_native_prepare_open','mode','fault_write')}
    sizes={n:(C.c_ubyte*1024).in_dll(lib,n+'_sizes') for n in ('read','write')}
    addresses={n:(C.c_uint32*1024).in_dll(lib,n+'_addresses') for n in ('read','write')}
    state=(C.c_ubyte*80)();sp=C.cast(C.byref(state,8),C.c_void_p)
    cache=(C.c_ubyte*40)();cp=C.cast(C.byref(cache,8),C.c_void_p)
    reader=(C.c_ubyte*32)();rp=C.cast(C.byref(reader,8),C.c_void_p)
    work=(C.c_ubyte*450)();wp=C.cast(C.byref(work,1),C.c_void_p)
    batch=(C.c_ubyte*252)();bp=C.cast(C.byref(batch,1),C.c_void_p)
    field=(C.c_ubyte*12)();fp=C.cast(C.byref(field,4),C.c_void_p)
    rng=random.Random(0x4695801);blank=7000
    def reset():
        for v in counters.values():v.value=0
        controls['mode'].value=0;controls['po_native_prepare_open'].value=1
    def start(fixture,capacity=120):
        match,image,layout,records=fixture;reset();controls['po_epoch'].value=0;memory[:]=image
        state[:]=b'\xa5'*80;cache[:]=b'\xa5'*40;reader[:]=b'\xa5'*32;work[:]=b'\xa5'*450;batch[:]=b'\xa5'*252
        assert direct(rp,match) and cache_init(cp,wp,rp) and init(sp,cp,blank,bp,capacity)
        assert batch[:]==[165]*252 and state[:8]==state[72:]==[165]*8
    def prepare(rows,buffer=0,start=48,wide=0):
        field[:]=b'\xa5'*12
        if not begin(sp,buffer,start,wide):return False
        for row in rows:
            if not push(sp,C.byref(row)):return False
        return bool(finish(sp,fp))
    def verify(fixture,rows,buffer,start,wide):
        match,image,layout,records=fixture;command=layout['fixed_addresses']['command_back' if buffer else 'command_front']
        assert bytes(field[:4])==bytes(field[8:])==b'\xa5'*4
        pointer,trim,gap=struct.unpack('<HBB',bytes(field[4:8]));assert pointer==command&65535 and gap==(176-start if wide else 0)
        assert trim==memory[command+9] and phase(sp)==2
        for index,y in enumerate([*range(81,232),80]):
            row=rows[y-80] if y<224 else Row(0,blank,blank,88,88,88)
            expected=records[row.id] if y<224 else bytes(22)
            record=bytes(memory[command+index*10:command+index*10+10]);at=int.from_bytes(record[:2],'little')|((record[2]&128)<<9)
            assert record[2]&127==row.x-16 and record[9]<=253
            prefix,length=window(record[9]);assert bytes(prefix)+bytes(memory[at+prefix:at+prefix+length])+bytes(22-prefix-length)==expected
            if y==80:assert record[9]==21
            previous=rows[y-81] if 81<=y<=224 else Row(0,blank,blank,88,88,88)
            assert record[3:9]==struct.pack('<HBHB',previous.a,previous.ax,previous.b,previous.bx)
        assert state[:8]==state[72:]==[165]*8 and batch[0]==batch[251]==work[0]==work[449]==165
    count=fields=0
    for fixture in fixtures:
        records=fixture[3];start(fixture,(10,20,120,250)[fixture[0]%4])
        for offset in range(0,len(records),144):
            rows=[Row(rid,rng.randrange(1,16384),rng.randrange(1,32768),rng.randrange(16,144),rng.randrange(256),rng.randrange(256)) for rid in range(offset,min(offset+144,len(records)))]
            count+=len(rows)
            while len(rows)<144:rows.append(Row(0,blank,blank,88,88,88))
            buffer=fields&1;wide=fields&1;cursor=rng.randrange(65 if wide else 49)
            assert prepare(rows,buffer,cursor,wide),(fixture[0],offset);verify(fixture,rows,buffer,cursor,wide);fields+=1
        print('PASS C command sources',fixture[0],len(records),flush=True)
    # Retained sources occur last after replacement requests; all returned
    # physical strips are checked after the entire field has been resolved.
    fixture=fixtures[11];start(fixture)
    first=[Row(i,blank,blank,143,88,88) for i in range(144)]
    second=[Row(i,blank,blank,143,88,88) for i in [*range(144,216),*range(72,144)]]
    assert prepare(first);verify(fixture,first,0,48,0)
    assert prepare(second,1);verify(fixture,second,1,48,0)
    # Sample every transfer kind at every possible partial-byte boundary.
    rows=[Row(500,blank,blank,143,88,88) for _ in range(144)]
    start(fixture);reset();assert prepare(rows);samples={}
    layout=fixture[2];command=layout['fixed_addresses']['command_front'];cache_layout=layout['native_source_cache']
    for write in (0,1):
        kind='write' if write else 'read';total=counters['writes' if write else 'reads'].value
        assert total<=1024
        for event in range(total):
            at,n=addresses[kind][event],sizes[kind][event]
            region='command' if command<=at<command+1520 else 'pixels' if cache_layout['pixels']<=at<cache_layout['pixels']+3168 else 'tags' if cache_layout['tags']<=at<cache_layout['tags']+288 else 'dirty' if at==31260 else 'source'
            samples.setdefault((write,region,n),(event+1,n))
    faults=0
    for (write,region,n),(event,_) in samples.items():
        for partial in range(n+1):
            for mode in (1,2,3):
                start(fixture);reset();controls['fault_write'].value=write;controls['mode'].value=mode
                counters['fault_at'].value=event;counters['partial'].value=partial
                assert not prepare(rows),(write,region,n,event,partial,mode)
                assert counters['faults'].value==1 and phase(sp)==0 and bytes(field)==b'\xa5'*12
                reset();assert direct(rp,11) and prepare(rows);verify(fixture,rows,0,48,0);faults+=1
    malformed=0
    start(fixture)
    for capacity in (0,9,11,251,255):
        before=bytes(state);before_batch=bytes(batch)
        assert not init(sp,cp,blank,bp,capacity) and bytes(state)==before and bytes(batch)==before_batch;malformed+=1
    for wrong_blank in (0,16384,32768):
        before=bytes(state);assert not init(sp,cp,wrong_blank,bp,120) and bytes(state)==before;malformed+=1
    for target,temporary in ((sp,wp),(wp,bp),(sp,sp),(cp,bp),(rp,bp)):
        before=bytes(state);assert not init(target,cp,blank,temporary,120) and bytes(state)==before;malformed+=1
    for offset,raw in ((31249,(0).to_bytes(3,'little')),(31249,(131071).to_bytes(3,'little')),
        (31252,fixture[1][31249:31252]),(32792,(len(fixture[3])).to_bytes(4,'little')),
        (32792,(500).to_bytes(4,'little'))):
        start(fixture);memory[offset:offset+len(raw)]=raw;before=bytes(state)
        assert not init(sp,cp,blank,bp,120) and bytes(state)==before;malformed+=1
    for buffer,cursor,wide in ((2,48,0),(0,49,0),(0,65,1),(0,48,2)):
        start(fixture);reset();assert not begin(sp,buffer,cursor,wide) and counters['writes'].value==counters['reads'].value==0;malformed+=1
    for bad in (Row(len(fixture[3]),blank,blank,88,88,88),Row(0xffffffff,blank,blank,88,88,88),
        Row(0,blank,blank,15,88,88),Row(0,blank,blank,144,88,88),Row(0,0,blank,88,88,88),
        Row(0,16384,blank,88,88,88),Row(0,blank,0,88,88,88),Row(0,blank,32768,88,88,88)):
        start(fixture);assert begin(sp,0,48,0);reset();assert not push(sp,C.byref(bad))
        assert counters['writes'].value==counters['reads'].value==0;malformed+=1
    start(fixture);assert begin(sp,0,48,0);field[:]=b'\xa5'*12
    assert not finish(sp,fp) and bytes(field)==b'\xa5'*12;malformed+=1
    # Independent coordinate arithmetic, all flags and malformed wide IDs.
    conversion_cases=20000;accepted=0;output=(C.c_ubyte*28)();op=C.cast(C.byref(output,8),C.c_void_p)
    for trial in range(conversion_cases):
        pr=Program(rng.randrange(40000),rng.randrange(40000),rng.randrange(32769),rng.randrange(32769),rng.randrange(256),rng.randrange(256),rng.randrange(256),rng.randrange(256) if trial%3 else rng.randrange(32))
        vw=View(blank,rng.randrange(34),rng.randrange(256),rng.randrange(3));rid=rng.randrange(40000);x=rng.randrange(256)
        ok=vw.origin<=32 and vw.tired<=1 and not pr.flags&224 and not(pr.flags&4 and not pr.flags&2) and not(pr.flags&8 and pr.flags&3!=3) and not(pr.flags&16 and not pr.flags&1)
        xx=((vw.origin*8+pr.sx)&255)+(176-vw.scroll if pr.flags&16 else 0)
        src=(pr.tired if vw.tired else pr.normal) if pr.flags&1 else rid;px=xx-8 if pr.flags&1 else x
        aa=pr.a if pr.flags&2 else blank;bb=pr.b if pr.flags&4 else blank
        ax=((vw.origin*8+pr.ax)&255)+176-vw.scroll if pr.flags&2 else 88
        bx=((vw.origin*8+pr.bx)&255)+176-vw.scroll if pr.flags&4 else 88
        ok=bool(ok and 16<=px<=143 and src<32768 and 0<aa<16384 and 0<bb<32768 and 0<=ax<=255 and 0<=bx<=255)
        output[:]=b'\xa5'*28;actual=bool(convert(C.byref(pr),C.byref(vw),rid,x,op));assert actual==ok
        if ok:
            result=Row.from_buffer_copy(bytes(output[8:20]));assert (result.id,result.a,result.b,result.x,result.ax,result.bx)==(src,aa,bb,px,ax,bx);accepted+=1
        else:assert bytes(output)==b'\xa5'*28
        assert bytes(output[:8])==bytes(output[20:])==b'\xa5'*8
    for path in (*sources,ROOT/'src/PunchOutNativeDirectCommands.h',Path(__file__),shim,library,out/'uzebox.h',ROOT/'tools/pack_native_packet_rows.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,profiles=14,
        source_records=count,fields=fields,retained_last_replacement=True,interrupted_transfer_faults_and_recoveries=faults,
        malformed_API_rejections=malformed,
        transfer_fault_kinds=[list(k) for k in samples],conversion_cases=conversion_cases,conversion_accepted=accepted,
        batch_capacities=[10,20,120,250],actor_prefetch_skew_verified=True,hidden_full_seed_verified=True,
        original_ROM_gameplay_pixels_verified=False,whole_game_preparation_deadline_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS direct C commands',count,'sources;',faults,'faults;',conversion_cases,'coordinate cases',flush=True)


if __name__=='__main__':main()
