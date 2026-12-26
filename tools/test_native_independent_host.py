#!/usr/bin/env python3
"""Compare rebuilt NR54 graph+independent decoding to unchanged original C."""
import argparse,ctypes as C,hashlib,json,struct,subprocess,random
from collections import Counter
from pathlib import Path
from avr_tools import host_compiler
from test_native_direct_metadata import queries
from generate_native_independent_storage import generate
ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True);bindings={};counts=Counter();digest=hashlib.sha256()
    (out/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();d=hashlib.sha256(raw).hexdigest();assert h is None or d==h,path
        assert bindings.get(str(path),d)==d,path;bindings[str(path)]=d;return raw
    allocation=json.loads(bind(a.layouts/'validation.json'));assert allocation['passed'] and allocation['image_ABI']=='PN54'
    for path,h in allocation['source_bindings'].items():bind(path,h)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef int8_t s8;typedef uint16_t u16;typedef int16_t s16;typedef uint32_t u32;typedef int32_t s32;\n');bind(out/'uzebox.h')
    storage=out/'NativeIndependentStorage.c';storage.write_text(generate());bind(storage)
    shim=out/'host.c';shim.write_text('''#include <string.h>
#include "PunchOutNativeDirectMetadata.h"
#include "PunchOutNativeRowExtended.h"
#include "NativeIndependent.h"
u8 image[131072];u32 physical_reads;
u8 PO_NativeRowStorage_Epoch(void){return 91;}
u8 PO_NativeRowStorage_ReadPhysical(u32 at,u8 *to,u8 n){if(!n || at>=131072UL || at+n>131072UL || (u32)(u16)at+n>65536UL)return 0;memcpy(to,image+at,n);++physical_reads;return 1;}
u16 state_size(void){return sizeof(PO_NativeRowStorage);}
u8 error_of(PO_NativeRowStorage *s){return s->error;}
u8 resolve(PO_NativeRowStorage *s,const u8 *key,const u8 *fg,u16 length,PO_NativeRowProgram *to){
 s->error=0;PO_NativeRowSelection selection;PO_NativeRowProgram value={0};
 if(!PO_NativeRowExtended_Find(s,key,fg,length,&selection))return 0;
 if(!(selection.flags&PO_ROW_SELECTION_BLANK)){
#ifdef INDEPENDENT
 if(!PO_NativeIndependent_Decode(s,selection.address,selection.bytes,selection.count,selection.index,&value))return 0;
#else
 if(!PO_NativeRowPredict_DecodeStorage(s,selection.address,selection.bytes,selection.count,selection.index,&value))return 0;
#endif
 }
 if(s->error)return 0;*to=value;return 1;
}
''');bind(shim)
    libraries=[]
    for kind in ('original','independent'):
        sources=[ROOT/'src/PunchOutNativeRowLookup.c',ROOT/'src/PunchOutNativeRowExtended.c',shim]
        sources+=([storage,ROOT/'src/NativeIndependentReference.c'] if kind=='independent' else [ROOT/'src/PunchOutNativeRowStorage.c',ROOT/'src/PunchOutNativeRowPredict.c'])
        for path in sources:bind(path)
        target=out/(kind+'.so');flags=['-DPO_NATIVE_ROW_STORAGE=1','-DPO_T3_CROWD_SLOT_BYTES=704','-I'+str(out),'-I'+str(ROOT/'src')]
        if kind=='independent':flags+=['-DINDEPENDENT=1']
        subprocess.run([host_compiler(),'-O2','-shared','-fPIC',*flags,*map(str,sources),'-o',str(target)],check=True);bind(target)
        lib=C.CDLL(str(target));lib.PO_NativeDirectMetadata_Init.argtypes=[C.c_void_p,C.c_void_p];lib.PO_NativeDirectMetadata_Init.restype=C.c_ubyte
        lib.resolve.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_uint16,C.c_void_p];lib.resolve.restype=C.c_ubyte;lib.error_of.argtypes=[C.c_void_p];lib.error_of.restype=C.c_ubyte;lib.state_size.restype=C.c_uint16
        libraries.append(lib)
    for item in allocation['cases']:
        m=item['match'];old=bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.bin');old_layout=json.loads(bind(ROOT/f'build/native-field-reuse-allocated-v106/fight-{m:02}.json'));new=bind(a.layouts/f'fight-{m:02}.bin',item['sha256'])
        stream=b''.join(old[s['address']:s['address']+s['bytes']] for s in old_layout['native_row_lookup']['segments']);qs=queries(stream)
        states=[]
        for lib,raw in zip(libraries,(old,new)):
            (C.c_ubyte*131072).in_dll(lib,'image')[:]=raw
            state=(C.c_ubyte*lib.state_size())();cache=(C.c_ubyte*18)(*([165]*18));assert lib.PO_NativeDirectMetadata_Init(state,C.byref(cache,1));states.append((state,cache))
        accepted=misses=errors=0
        for key,fg in qs:
            results=[]
            for lib,(state,cache) in zip(libraries,states):
                k=(C.c_ubyte*7).from_buffer_copy(key);f=(C.c_ubyte*max(1,len(fg))).from_buffer_copy(fg or b'\0');output=(C.c_ubyte*32)(*([165]*32))
                ok=lib.resolve(state,k,f,len(fg),C.byref(output,8));err=lib.error_of(state)
                assert bytes(k)==key and bytes(f)[:len(fg)]==fg and cache[0]==cache[17]==165
                assert bytes(output[:8])==bytes(output[24:])==b'\xa5'*8
                if not ok:assert bytes(output)==b'\xa5'*32
                results.append((ok,err,bytes(output[8:24])))
            assert results[0]==results[1],(m,key.hex(),fg.hex(),results)
            ok,err,result=results[0];accepted+=bool(ok);misses+=not ok;errors+=bool(err);digest.update(bytes((m,ok,err))+key+struct.pack('<H',len(fg))+fg+result)
        assert accepted and not errors,(m,'query corpus did not exercise valid rows',accepted,errors)
        counts['queries']+=len(qs);counts['accepted']+=accepted;counts['misses']+=misses
        print('PASS NR54 original-C queries',m,len(qs),'accepted',accepted,'misses',misses,flush=True)
    for p in (Path(__file__),ROOT/'tools/generate_native_independent_storage.py',ROOT/'tools/test_native_direct_metadata.py',ROOT/'src/NativeIndependent.h',ROOT/'src/PunchOutNativeRowStorage.h',ROOT/'src/PunchOutNativeRowPredict.h'):bind(p)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,ship_eligible=False,profiles=14,all_original_C_query_results_and_program_bytes_exact=True,counts=dict(counts),result_sha256=digest.hexdigest(),actual_AVR=False,physical_field469_verified=False,whole_bout_pacing_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS independent host',dict(counts),digest.hexdigest(),flush=True)
if __name__=='__main__':main()
