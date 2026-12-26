#!/usr/bin/env python3
"""Count hard base-pose rows after the real C hybrid source classifier.

Normal48 and wide64 policies are measured, including cross-policy pose pairs.
Other erase policies/native composite rows and all runtime cache costs remain
outside this necessary, not sufficient, capacity test.
"""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from avr_tools import host_compiler
from native_pose_forest import restore
from test_native_direct_hybrid import Span,Plan,window

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--layouts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or digest==actual,path
        bindings[str(path.resolve())]=actual;return raw
    previous=json.loads(bind(a.layouts/'validation.json'));assert previous['passed']
    for path,digest in previous['source_bindings'].items():bind(Path(path),digest)
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;typedef uint32_t u32;\n')
    source=ROOT/'src/PunchOutNativeDirectRaster.c';library=out/'plan.so'
    subprocess.run([host_compiler(),'-O2','-shared','-fPIC','-I'+str(out),'-I'+str(ROOT/'src'),str(source),'-o',str(library)],check=True)
    lib=C.CDLL(str(library));plan=lib.PO_NativeDirectRaster_Plan
    plan.argtypes=[C.POINTER(Span),C.c_ubyte,C.c_ubyte,C.c_ubyte,C.POINTER(Plan)];plan.restype=C.c_ubyte
    cases=[]
    for case in previous['cases']:
        match=case['match'];layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        image=bind(a.layouts/f'fight-{match:02}.bin',case['sha256']);parts=layout['packed_records']['segments']
        packet=bytearray(layout['packed_records']['bytes'])
        for part in parts:packet[part['logical']:part['logical']+part['bytes']]=image[part['address']:part['address']+part['bytes']]
        count,height=struct.unpack_from('<HB',image,32778);base=struct.unpack_from('<I',image,32800)[0];programs=[]
        for i in range(count):
            at,token=struct.unpack_from('<HH',image,33088+i*4);parent=token>>9
            programs.append(dict(parent=parent-1 if parent else None,program=image[base+at:base+at+(token&511)]))
        rows=restore(programs,height);sets=[];stats={1:0,2:0,3:0,4:0}
        for wide,start in ((0,48),(1,64)):
            for raw in rows:
                hard=set()
                for at in range(0,len(raw),3):
                    rid,x=struct.unpack_from('<HB',raw,at);offset,code=struct.unpack_from('<HB',packet,12+rid*3)
                    prefix,length=window(code);physical=0
                    if length:
                        logical=12+3*layout['packed_records']['records']+offset
                        part=next(s for s in parts if s['logical']<=logical and logical+length<=s['logical']+s['bytes'])
                        physical=part['address']+logical-part['logical']
                    span=Span(physical,prefix,length);output=Plan()
                    assert plan(C.byref(span),x+16,start,wide,C.byref(output));stats[output.kind]+=1
                    if output.kind==3:hard.add(rid)
                sets.append(hard)
        maximum_single=max(map(len,sets));maximum_union=max(len(a|b) for a in sets for b in sets)
        item=dict(match=match,poses=count,policies=['normal48','wide64'],pose_policy_pairs=len(sets)**2,
            classification_counts=stats,maximum_single_hard_rows=maximum_single,
            maximum_pair_hard_rows=maximum_union,expanded_pixels_and_ID_bytes=maximum_union*24,
            free_bytes=layout['free_bytes'],command_stride_extra_bytes=304,
            remaining_after_pixels_IDs_and_command_growth=layout['free_bytes']-maximum_union*24-304)
        cases.append(item);print('HYBRID BASE CACHE',match,maximum_single,'single;',maximum_union,'pair; remaining',item['remaining_after_pixels_IDs_and_command_growth'],flush=True)
    for path in (Path(__file__),source,ROOT/'src/PunchOutNativeDirectRaster.h',ROOT/'tools/native_pose_forest.py',
        ROOT/'tools/test_native_direct_hybrid.py',library,out/'uzebox.h'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        actual_C_source_classifier=True,base_opponent_poses_only=True,all_erase_policies_included=False,
        native_composition_capacity_proven=False,cache_implemented=False,preparation_deadline_verified=False,
        includes_replacement_pinning_or_alignment_overhead=False,cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
