#!/usr/bin/env python3
"""Exercise the portable memo transaction specification on allocated128K images.

Host/model IO only; real AVR transport and source-cache pinning integration
remain required. Every injected transfer fault is followed by a fresh rebuild.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from avr_tools import host_compiler
ROOT=Path(__file__).resolve().parents[1]


class State(C.Structure):
    _fields_=[('base',C.c_uint32),('rows',C.c_uint16),('generation',C.c_uint16),('match',C.c_ubyte),('epoch',C.c_ubyte),('error',C.c_ubyte),('phase',C.c_ubyte),('ready',C.c_ubyte),('next',C.c_ubyte),('mask',C.c_ubyte*18)]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
    (a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest();assert h is None or h==digest,path
        assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    allocation=json.loads(bind(ROOT/'build/native-row-memo-allocated-v104/validation.json'));assert allocation['passed']
    for path,h in allocation['source_bindings'].items():bind(path,h)
    stub=a.output/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;\n');bind(stub)
    fixture=a.output/'provider.c';fixture.write_text('''#include <assert.h>
#include <string.h>
#include "NativeRowMemoProtocol.h"
#define image memo_test_image
#define epoch memo_test_epoch
#define opened memo_test_opened
#define mode memo_test_mode
#define step memo_test_step
#define at_fault memo_test_at_fault
#define partial memo_test_partial
#define faults memo_test_faults
#define writes memo_test_writes
#define read_bytes memo_test_read_bytes
#define write_bytes memo_test_write_bytes
#define base memo_test_base
u8 image[131072],epoch=77,opened=1,mode;
u32 step,at_fault,partial,faults,writes,read_bytes,write_bytes,base;
u8 PO_NativeSourceCache_IsOpen(void){return opened;}
u8 PO_NativeSourceCache_Epoch(void){return epoch;}
static u8 transfer(u32 at,u8 *to,const u8 *from,u8 n){
 assert(n && at<131072UL && at+n<=131072UL && (u32)(u16)at+n<=65536UL);
 if(from)assert(at>=base && at+n<=base+2240);
 else assert((at>=base && at+n<=base+2240) || (at>=130464UL && at+n<=130488UL) || (at>=7962 && at+n<=8173));
 ++step;u8 fault=mode && step==at_fault;u8 count=fault?(partial<n?partial:n):n;
 if(from){memcpy(image+at,from,count);++writes;write_bytes+=count;}else{memcpy(to,image+at,count);read_bytes+=count;}
 if(fault){++faults;if(mode==2)++epoch;if(mode==3)opened=0;return mode!=1;}
 return 1;
}
u8 PO_NativeSourceCache_Read(u32 at,u8 *to,u8 n){return transfer(at,to,0,n);}
u8 PO_NativeSourceCache_Write(u32 at,const u8 *from,u8 n){return transfer(at,0,from,n);}
''');bind(fixture)
    sources=[ROOT/'src/NativeRowMemoProtocolReference.c',ROOT/'src/NativeRowMemoDirtyReference.c',fixture]
    for path in [*sources,ROOT/'src/NativeRowMemo.h',ROOT/'src/NativeRowMemoProtocol.h',ROOT/'src/PunchOutNativeTileStorage.h']:bind(path)
    library=a.output/'protocol.so';subprocess.run([host_compiler(),'-O2','-shared','-fPIC','-I'+str(a.output),'-I'+str(ROOT/'src'),*map(str,sources),'-o',str(library)],check=True);bind(library)
    lib=C.CDLL(str(library));assert C.sizeof(State)==32
    image=(C.c_ubyte*131072).in_dll(lib,'memo_test_image');ctrl={n:C.c_uint32.in_dll(lib,"memo_test_"+n) for n in ('step','at_fault','partial','faults','writes','read_bytes','write_bytes','base')}
    epoch=C.c_ubyte.in_dll(lib,'memo_test_epoch');opened=C.c_ubyte.in_dll(lib,'memo_test_opened');mode=C.c_ubyte.in_dll(lib,'memo_test_mode')
    functions={n:getattr(lib,'PO_NativeRowMemoReference_'+n) for n in ('Init','Begin','Load','Store','Commit')}
    functions['Init'].argtypes=[C.POINTER(State),C.c_ubyte,C.c_uint16,C.c_uint16]
    functions['Begin'].argtypes=[C.POINTER(State),C.c_void_p,C.c_void_p,C.c_void_p]
    for n in ('Load','Store'):functions[n].argtypes=[C.POINTER(State),C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_void_p]
    functions['Commit'].argtypes=[C.POINTER(State)]
    for f in functions.values():f.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    work=(C.c_ubyte*450)();wp=C.cast(C.byref(work,1),C.c_void_p);output=(C.c_ubyte*13)();op=C.cast(C.byref(output,1),C.c_void_p)
    s=State();counts={};checksum=hashlib.sha256()
    def controls():
        mode.value=0;opened.value=1
        for n in ('step','at_fault','partial','faults','writes','read_bytes','write_bytes'):ctrl[n].value=0
    def recipe(i,salt=0):return struct.pack('<IHHBBB',(i*17+salt*7)%s.rows,100+i%200,300+i,16+(i+salt)%128,(88+i+salt)&255,88)
    def view(oam,cfg,y):
        split=oam[0]+2
        return cfg[4] if y<split else ((cfg[4]&248)|(cfg[5]&7)) if y==split else cfg[5]
    def drive(cfg,oam,changed=False,require_fresh=False):
        work[:]=b'\xa5'*450
        ok=functions['Begin'](C.byref(s),array(cfg),array(oam),wp)
        assert work[0]==work[449]==165
        if not ok:return False,0,0
        if require_fresh:assert not s.ready and bytes(s.mask)==b'\xff'*18
        hits=misses=0
        for i in range(144):
            y=i+80;high=int(changed and 111<=y<122);v=view(oam,cfg,y)
            # A synthetic row producer changes only rows already conservatively
            # invalidated, plus the deliberately changed distant latch span.
            altered=changed and (88<=y<96 or 100<=y<108 or high)
            raw=recipe(i,int(altered));output[:]=b'\xa5'*13
            status=functions['Load'](C.byref(s),y,high,v,op)
            assert output[0]==output[12]==165
            if status!=2:assert bytes(output)==b'\xa5'*13
            if not status:return False,hits,misses
            if status==2:assert bytes(output[1:12])==raw;hits+=1
            else:
                misses+=1;source=array(raw)
                if not functions['Store'](C.byref(s),y,high,v,source):return False,hits,misses
                assert bytes(source)==raw
        return bool(functions['Commit'](C.byref(s))),hits,misses
    initial_oam=bytes((255,0,0,0))*64
    seeds={}
    for item in allocation['cases']:
        match=item['match'];path=ROOT/f'build/native-row-memo-allocated-v104/fight-{match:02}.bin';raw=bind(path,item['sha256']);image[:]=raw;ctrl['base'].value=item['address'];controls();s=State()
        rows=int.from_bytes(raw[31258:31260],'little');cfg=bytes((match,8,29,1,176,176,0,7,0))
        assert functions['Init'](C.byref(s),match,7,rows);assert s.phase==0 and image[s.base+4]==0
        cold=drive(cfg,initial_oam,require_fresh=True);assert cold==(True,0,144),cold
        epoch.value=(epoch.value+1)&255;controls();warm=drive(cfg,initial_oam);assert warm==(True,144,0),warm
        assert s.phase==2 and image[s.base+4]==1
        assert bytes(image[:s.base])==raw[:s.base] and bytes(image[s.base+2240:])==raw[s.base+2240:]
        seeds[match]=(bytes(image),bytes(s),cfg,rows);checksum.update(bytes(image[s.base:s.base+2240]))
    counts['cold_and_warm_fields']=28
    baseline,state,cfg,rows=seeds[11];base=State.from_buffer_copy(state).base
    changed_oam=bytearray(initial_oam);changed_oam[8]=99;changed_oam[11]=42
    def restore(changed=True):
        nonlocal s
        image[:]=baseline;s=State.from_buffer_copy(state);ctrl['base'].value=base;epoch.value=91;controls()
        if changed:image[7962]^=1
    restore();ok,hits,misses=drive(cfg,bytes(changed_oam),True);assert ok and hits and misses
    steps=ctrl['step'].value;counts['changed_field_hits']=hits;counts['changed_field_misses']=misses;counts['changed_field_transfers']=steps
    faults=0
    for kind in (1,2,3):
        for at in range(1,steps+1):
            for partial in (0,6,255):
                restore();mode.value=kind;ctrl['at_fault'].value=at;ctrl['partial'].value=partial
                ok,_,_=drive(cfg,bytes(changed_oam),True)
                assert not ok and ctrl['faults'].value==1 and s.phase==0 and s.error,(kind,at,partial)
                assert bytes(output[:1])==bytes(output[12:])==b'\xa5'
                if image[base+4]==1:
                    memo=bytes(image[base:base+2240]);old=baseline[base:base+2240]
                    assert memo==old or (s.next==144 and memo[16:272]==bytes(changed_oam)),(kind,at,partial,'incoherent ready')
                controls();epoch.value=(epoch.value+1)&255
                assert drive(cfg,bytes(changed_oam),True,require_fresh=True)[0]
                faults+=1
    counts['partial_IO_epoch_close_cases']=faults
    for index in range(24):
        restore(False);before=bytes(s);image[130464+index]^=1
        assert not functions['Init'](C.byref(s),11,7,rows) and bytes(s)==before and not ctrl['writes'].value
    counts['directory_corruptions_rejected']=24
    for offset in range(16,483):
        restore(False);image[base+offset]^=128
        assert not functions['Begin'](C.byref(s),array(cfg),array(initial_oam),wp) and s.error==1 and image[base+4]==0,offset
    counts['header_input_single_byte_corruptions_rejected']=467
    row_corruptions=0
    for index in range(12):
        restore(False);image[base+512+index]^=128
        assert functions['Begin'](C.byref(s),array(cfg),array(initial_oam),wp)
        output[:]=b'\xa5'*13
        assert not functions['Load'](C.byref(s),80,0,176,op) and bytes(output)==b'\xa5'*13 and s.error==1
        row_corruptions+=1
    counts['record_single_byte_corruptions_rejected']=row_corruptions
    for bad in ('early-commit','wrong-y','bad-high','bad-source','bad-upper-ID','bad-PC','bad-x'):
        restore(False);assert functions['Begin'](C.byref(s),array(cfg),array(initial_oam),wp)
        if bad=='early-commit':ok=functions['Commit'](C.byref(s))
        elif bad=='wrong-y':ok=functions['Load'](C.byref(s),81,0,176,op)
        elif bad=='bad-high':ok=functions['Load'](C.byref(s),80,2,176,op)
        else:
            raw=bytearray(recipe(0))
            if bad=='bad-source':raw[:4]=struct.pack('<I',s.rows)
            elif bad=='bad-upper-ID':raw[2]=1
            elif bad=='bad-PC':raw[4:6]=bytes(2)
            else:raw[8]=15
            ok=functions['Store'](C.byref(s),80,0,176,array(raw))
        assert not ok and s.phase==0 and s.error and image[base+4]==0,bad
    counts['phase_and_namespace_cases']=7
    for path in (Path(__file__),ROOT/'tools/avr_tools.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,portable_transaction_specification=True,
        actual_AVR_execution=False,actual_kernel_SPI=False,production_row_cache_implemented=False,current_source_pinning_proved=False,
        cache_keys_and_rows_transactional=True,failed_fields_force_fresh_on_reentry=True,
        all14_allocated_images_checked=True,state_bytes=32,workspace_bytes=448,counts=counts,
        result_sha256=checksum.hexdigest(),source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS memo transaction specification',counts,flush=True)

if __name__=='__main__':main()
