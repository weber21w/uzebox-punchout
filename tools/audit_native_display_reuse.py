#!/usr/bin/env python3
"""Audit all retained ROM displays for row coverage and temporal reuse.

Uses the source-bound portable row oracle, not an AVR timing or pixel proof.
Semantic equality does not prove source-cache slots still contain those pixels.
"""
import argparse
from collections import Counter
import ctypes as C
import hashlib
import json
from pathlib import Path
import struct
import zlib
from build_native_tile_storage import shadow_addresses
from capture_native_display import unpack,metadata
ROOT=Path(__file__).resolve().parents[1]
UNKNOWN=b'\xff'*11


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True);(a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n')
    bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert h is None or h==digest,path;assert bindings.get(str(path),digest)==digest,path
        bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(path));assert d['passed'],path
        for path,h in d['source_bindings'].items():bind(path,h)
        return d
    captures=report(ROOT/'build/native-roster-display-v54/validation.json')
    report(ROOT/'build/native-referee-fight-rows-host-v76/validation.json')
    native=report(ROOT/'build/native-motion-verification-v102.json')
    assert not native['ship_eligible'] and captures['original_ROM_executed'] and not captures['invincible'] and not captures['post_entry_repairs']
    libpath=ROOT/'build/native-referee-fight-rows-host-v76/fight.so';bind(libpath);lib=C.CDLL(str(libpath));ptr=C.POINTER(C.c_ubyte)
    lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte
    lib.foreground_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];lib.foreground_frame.restype=C.c_ubyte
    lib.produce.argtypes=[ptr,ptr,C.c_uint16,C.c_ubyte,ptr];lib.produce.restype=C.c_ubyte
    lib.debug.argtypes=[ptr,C.POINTER(C.c_ubyte)]
    scalarpath=ROOT/'build/native-foreground-delta-sequence-avr-v68/reference.so';bind(scalarpath);scalar=C.CDLL(str(scalarpath))
    scalar.reference_init.argtypes=[ptr,C.c_ubyte];scalar.reference_init.restype=C.c_ubyte
    scalar.reference_frame.argtypes=[ptr,*([C.c_ubyte]*5),ptr];scalar.reference_frame.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    positions=shadow_addresses();cases=[];totals=Counter();global_hist=Counter();failures=[];digest=hashlib.sha256()
    for case in captures['cases']:
        match=case['match'];tag=f"m{match:02}-{case['profile']}";path=ROOT/'build/native-roster-display-v54'/case['snapshot_file'];bind(path,case['sha256']);snaps=unpack(path)
        image=bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin');image_buffer=array(image)
        legacy=bind(ROOT/f'build/native-foreground-allocated-v62/fight-{match:02}.bin');assert scalar.reference_init(array(legacy),match)
        remap=json.loads(bind(ROOT/f'build/native-stable-foreground-allocated-v72/mapping-{match:02}.json'))['mapping']
        collected=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/collection-{match:02}.json'))['mapping']
        vectors=[];keys=[];failed_here=[];accepted=0
        for index,snap in enumerate(snaps):
            m=metadata(snap);height=16 if m['control']&32 else 8;oam=array(snap[2048:2304]);shadow=bytes(snap[at-8192] for at in positions)
            assert m['top_coarse']==m['bottom_coarse']==1 and not m['vertical_scroll'] and not m['vertical_coarse']
            assert lib.start(image_buffer,match,array(shadow))
            fg=(C.c_ubyte*432)();old=(C.c_ubyte*432)()
            assert lib.foreground_frame(oam,height,m['low_fe'],m['high_fe'],match,m['bottom_scroll'],fg)
            assert scalar.reference_frame(oam,height,m['low_fe'],m['high_fe'],match,m['bottom_scroll'],old)
            result=[]
            for tired in (0,1):
                rows=bytearray()
                for i in range(144):
                    rid,x=struct.unpack_from('<HB',bytes(fg),i*3);oid,ox=struct.unpack_from('<HB',bytes(old),i*3)
                    assert rid==collected[str(int(remap.get(str(oid),oid)))] and x==ox,(tag,index,i,'foreground mismatch')
                    settings=array(bytes((i+80,height,m['low_fe'],m['high_fe'],match,m['bottom_scroll'],m['top_scroll'],tired)))
                    output=array(b'\xa5'*11);ok=lib.produce(oam,settings,rid,x,output)
                    if ok:
                        raw=bytes(output);assert raw[2:4]==b'\0\0';accepted+=1
                    else:
                        assert bytes(output)==b'\xa5'*11
                        debug=(C.c_ubyte*7)();error=C.c_ubyte();lib.debug(debug,C.byref(error))
                        detail=dict(match=match,profile=case['profile'],snapshot=index,y=i+80,tired=tired,key=bytes(debug).hex(),error=error.value)
                        failed_here.append(detail);raw=UNKNOWN
                    rows.extend(raw)
                result.append(bytes(rows))
            vectors.append(result)
            # Conservative full-render input key: entire OAM, mutable strip,
            # palette and all captured PPU/mapper control bytes. It deliberately
            # includes fields beyond the row planner's smaller source struct.
            keys.append(snap[2048:2304]+shadow+snap[2304:])
        unknown=len(failed_here);failures.extend(failed_here[:16])
        raw=struct.pack('<4sHHH',b'RU01',len(snaps),2,144)+b''.join(r for pair in vectors for r in pair)
        artifact=a.output/(tag+'.rows.z');artifact.write_bytes(zlib.compress(raw,9));bind(artifact)
        digest.update(hashlib.sha256(raw).digest())
        hist=Counter();same_inputs=0;same_semantics=0;comparable=same_rows=0;previous=None
        for index in case['fields']:
            if previous is not None:
                same_inputs+=keys[index]==keys[previous]
                for tired in (0,1):
                    current,old=vectors[index][tired],vectors[previous][tired];same=comp=0
                    for i in range(144):
                        c,o=current[i*11:i*11+11],old[i*11:i*11+11]
                        if c!=UNKNOWN and o!=UNKNOWN:comp+=1;same+=c==o
                    comparable+=comp;same_rows+=same
                    if comp==144:
                        hist[144-same]+=1;same_semantics+=same==144
            previous=index
        item=dict(match=match,profile=case['profile'],unique_snapshots=len(snaps),updates=case['updates'],
            accepted_rows=accepted,unresolved_rows=unknown,complete_native_input_repeats=same_inputs,
            comparable_row_transitions=comparable,same_semantic_rows=same_rows,full_semantic_field_repeats=same_semantics,
            changed_row_histogram=dict(sorted(hist.items())),failure_examples=failed_here[:16])
        cases.append(item);global_hist.update(hist);totals.update({k:item[k] for k in ('unique_snapshots','updates','accepted_rows','unresolved_rows','complete_native_input_repeats','comparable_row_transitions','same_semantic_rows','full_semantic_field_repeats')})
        print('AUDIT',tag,'snapshots',len(snaps),'rows',accepted,'unknown',unknown,'same rows',same_rows,'/',comparable,flush=True)
        (a.output/'progress.json').write_text(json.dumps(dict(totals=dict(totals),cases=cases),indent=2)+'\n')
    for path in (Path(__file__),ROOT/'tools/build_native_tile_storage.py',ROOT/'tools/capture_native_display.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,audit_only=True,ship_eligible=False,original_ROM_captured_inputs=True,fresh_ROM_execution=False,
        actual_AVR_execution=False,all_rows_resolved=not totals['unresolved_rows'],
        source_cache_lifetime_proved=False,pixel_equivalence_proved=False,timing_gate_proved=False,
        totals=dict(totals),changed_row_histogram=dict(sorted(global_hist.items())),cases=cases,
        result_sha256=digest.hexdigest(),source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('AUDIT COMPLETED',dict(totals),'digest',digest.hexdigest(),flush=True)

if __name__=='__main__':main()
