#!/usr/bin/env python3
"""Compare grouped NR54 results against eight unchanged original NR52 queries."""
import argparse,ctypes as C,hashlib,json,random,struct,subprocess
from collections import Counter
from pathlib import Path
from avr_tools import host_compiler
from generate_native_independent_storage import generate
from test_native_direct_metadata import queries
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={};counts=Counter();digest=hashlib.sha256();traffic=[];rng=random.Random(0x46911201)
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path),actual)==actual,path;bindings[str(path)]=actual;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed']
        for path,h in v['source_bindings'].items():bind(path,h)
        return v
    alloc=report(a.layouts/'validation.json');oldtest=report(ROOT/'build/native-independent-host-v110/validation.json')
    oldpath=ROOT/'build/native-independent-host-v110/original.so';bind(oldpath);old=C.CDLL(str(oldpath))
    stub=out/'uzebox.h';stub.write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(stub)
    storage=out/'NativeIndependentStorage.c';storage.write_text(generate());bind(storage)
    shim=out/'host.c';shim.write_text('''#include <string.h>
#include "PunchOutNativeDirectMetadata.h"
#include "PunchOutNativeRowExtended.h"
#include "NativeIndependentGroup.h"
u8 image[131072];u32 physical_bytes,physical_calls;
u8 PO_NativeRowStorage_Epoch(void){return 91;}
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 n){if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return 0;memcpy(to,image+at,n);physical_bytes+=n;++physical_calls;return 1;}
u16 state_size(void){return sizeof(PO_NativeRowStorage);}
u8 error_of(PO_NativeRowStorage *s){return s->error;}
void fresh(PO_NativeRowStorage *s){s->cache_valid=0;s->error=0;physical_bytes=physical_calls=0;}
u8 scalar(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,PO_NativeRowProgram *to){
 s->error=0;PO_NativeRowSelection selection;PO_NativeRowProgram value={0};
 if(!PO_NativeRowExtended_Find(s,key,fg,length,&selection))return 0;
 if(!(selection.flags&PO_ROW_SELECTION_BLANK) && !PO_NativeIndependent_Decode(s,selection.address,selection.bytes,selection.count,selection.index,&value))return 0;
 if(s->error)return 0;*to=value;return 1;
}
''');bind(shim)
    sources=[storage,shim,*[ROOT/'src'/n for n in ('NativeIndependentGroup.c','NativeIndependentReference.c','PunchOutNativeRowLookup.c','PunchOutNativeRowExtended.c')]]
    for path in sources:bind(path)
    so=out/'group.so';subprocess.run([host_compiler(),'-O2','-shared','-fPIC','-DPO_NATIVE_ROW_STORAGE=1','-DPO_T3_CROWD_SLOT_BYTES=704','-I'+str(out),'-I'+str(ROOT/'src'),*map(str,sources),'-o',str(so)],check=True);bind(so);group=C.CDLL(str(so))
    for lib in (old,group):
        lib.PO_NativeDirectMetadata_Init.argtypes=[C.c_void_p,C.c_void_p];lib.PO_NativeDirectMetadata_Init.restype=C.c_ubyte;lib.state_size.restype=C.c_uint16;lib.error_of.argtypes=[C.c_void_p];lib.error_of.restype=C.c_ubyte
    old.resolve.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_uint16,C.c_void_p];old.resolve.restype=C.c_ubyte
    group.scalar.argtypes=old.resolve.argtypes;group.scalar.restype=C.c_ubyte;group.fresh.argtypes=[C.c_void_p]
    group.PO_NativeIndependent_Group.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_uint16,C.c_void_p,C.c_void_p];group.PO_NativeIndependent_Group.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*max(1,len(raw))).from_buffer_copy(raw or b'\0')
    states=[]
    def compare(m,key,fg,label):
        key=bytes(key);fg=bytes(fg);k=array(key);f=array(fg);expected=[];mask=0
        for fine in range(8):
            kk=array(key[:4]+bytes((fine,))+key[5:]);value=(C.c_ubyte*32)(*([165]*32));ok=old.resolve(states[0][0],kk,f,len(fg),C.byref(value,8));assert not old.error_of(states[0][0])
            assert bytes(value[:8])==bytes(value[24:])==b'\xa5'*8
            if not ok:assert bytes(value)==b'\xa5'*32
            else:mask|=1<<fine
            expected.append(bytes(value[8:24]))
        output=(C.c_ubyte*160)(*([165]*160));group.fresh(states[1][0]);ok=group.PO_NativeIndependent_Group(states[1][0],k,f,len(fg),C.byref(output,8),C.byref(output,136));err=group.error_of(states[1][0])
        assert ok and not err,(m,key.hex(),fg.hex(),label,ok,err)
        assert output[136]==mask and bytes(output[:8])==b'\xa5'*8 and bytes(output[137:])==b'\xa5'*23
        assert [bytes(output[8+i*16:24+i*16]) for i in range(8)]==expected,(m,label,key.hex(),fg.hex(),mask,output[136],next((i for i in range(8) if bytes(output[8+i*16:24+i*16])!=expected[i]),None))
        assert bytes(k)==key and bytes(f)[:len(fg)]==fg and all(cache[0]==cache[-1]==165 for _,cache in states)
        grouped_bytes=C.c_uint32.in_dll(group,'physical_bytes').value;grouped_calls=C.c_uint32.in_dll(group,'physical_calls').value
        if label=='catalog':
            group.fresh(states[1][0])
            for fine in range(8):
                kk=array(key[:4]+bytes((fine,))+key[5:]);value=(C.c_ubyte*16)(*([165]*16));ok=group.scalar(states[1][0],kk,f,len(fg),value);assert ok==bool(mask&(1<<fine)) and bytes(value)==expected[fine]
            scalar_bytes=C.c_uint32.in_dll(group,'physical_bytes').value;scalar_calls=C.c_uint32.in_dll(group,'physical_calls').value
            traffic.append((m,grouped_bytes,scalar_bytes,grouped_calls,scalar_calls))
        counts[label+'_groups']+=1;counts[label+'_queries']+=8;counts[label+'_accepted_rows']+=mask.bit_count();digest.update(bytes((m,mask))+key+struct.pack('<H',len(fg))+fg+b''.join(expected))
    for case in alloc['cases']:
        m=case['match'];oldraw=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.bin');oldlayout=json.loads(bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.json'));newraw=bind(a.layouts/f'fight-{m:02}.bin',case['sha256']);states=[]
        for lib,raw in ((old,oldraw),(group,newraw)):
            (C.c_ubyte*131072).in_dll(lib,'image')[:]=raw;state=(C.c_ubyte*lib.state_size())();cache=(C.c_ubyte*18)(*([165]*18));assert lib.PO_NativeDirectMetadata_Init(state,C.byref(cache,1));states.append((state,cache))
        stream=b''.join(oldraw[s['address']:s['address']+s['bytes']] for s in oldlayout['native_row_lookup']['segments']);qq=queries(stream);groups=sorted(set((key[:4]+b'\0'+key[5:],fg) for key,fg in qq));assert len(groups)*8==len(qq)
        for key,fg in groups:compare(m,key,fg,'catalog')
        for n in range(128):
            key,fg=rng.choice(groups);key=bytearray(key);fg=bytearray(fg)
            for _ in range(rng.randrange(1,4)):
                if fg and rng.randrange(2):fg[rng.randrange(len(fg))]=rng.randrange(256)
                else:key[rng.choice((0,1,2,3,5,6))]=rng.randrange(256)
            compare(m,key,fg,'seeded')
        print('PASS grouped original-C',m,len(groups),'groups',flush=True)
    for path in (Path(__file__),ROOT/'src/NativeIndependentGroup.h',ROOT/'src/NativeIndependent.h',ROOT/'tools/generate_native_independent_storage.py',ROOT/'tools/test_native_direct_metadata.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,profiles=14,counts=dict(counts),all_eight_fine_results_equal_unchanged_original_C=True,all_record_program_bytes_and_unknown_masks_exact=True,result_sha256=digest.hexdigest(),same_NR54_cold_group_traffic=traffic,group_payload_bytes=sum(r[1] for r in traffic),scalar_payload_bytes=sum(r[2] for r in traffic),group_read_calls=sum(r[3] for r in traffic),scalar_read_calls=sum(r[4] for r in traffic),actual_AVR=False,live_renderer_integrated=False,field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS grouped host',dict(counts),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
