#!/usr/bin/env python3
"""Check a conservative semantic-row invalidation rule on all retained fields.

Reference for a future assembly row memo. No production cache, SRAM/SPI
allocation, source-slot lifetime, graphics pixels or deadline proof is implied.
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


def dirty_rows(old_oam,new_oam,old_shadow,new_shadow,old_meta,new_meta,old_high,new_high,old_tag=0,new_tag=0):
    assert len(old_oam)==len(new_oam)==256 and len(old_shadow)==len(new_shadow)==211
    assert len(old_high)==len(new_high)==144
    dirty=[False]*144
    def span(first,end):
        for y in range(max(80,first),min(224,end)):dirty[y-80]=True
    old_height=16 if old_meta['control']&32 else 8;new_height=16 if new_meta['control']&32 else 8
    if old_tag!=new_tag or old_height!=new_height or any(old_meta[k]!=new_meta[k] for k in ('low_fe','high_fe')):
        return [True]*144
    for slot in range(64):
        at=slot*4
        if old_oam[at:at+4]!=new_oam[at:at+4]:
            span(old_oam[at]+1,old_oam[at]+1+old_height)
            span(new_oam[at]+1,new_oam[at]+1+new_height)
    for index,(old,new) in enumerate(zip(old_shadow,new_shadow)):
        if old==new:continue
        if index<80:band=11+index//5
        elif index<85 or 197<=index<200:band=27
        elif index<95:continue  # Unfetched rows28/29; Load never uses them.
        elif index<197:band=17+(index-95)//17
        elif index<203:
            span(17*8,20*8);continue  # Mutable referee palette quadrants.
        else:band=24
        span(band*8,(band+1)*8)
    def viewport(meta,oam,y):
        split=oam[0]+2;top=meta['top_scroll'];bottom=meta['bottom_scroll']
        return top if y<split else ((top&248)|(bottom&7)) if y==split else bottom
    for i,y in enumerate(range(80,224)):
        if old_high[i]!=new_high[i] or viewport(old_meta,old_oam,y)!=viewport(new_meta,new_oam,y):dirty[i]=True
    return dirty


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True);(a.output/'validation.json').write_text('{"passed":false,"ship_eligible":false}\n');bindings={}
    def bind(path,h=None):
        path=Path(path).resolve();raw=path.read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert h is None or h==digest,path;assert bindings.get(str(path),digest)==digest,path;bindings[str(path)]=digest;return raw
    def report(path):
        d=json.loads(bind(path));assert d['passed'],path
        for path,h in d['source_bindings'].items():bind(path,h)
        return d
    audit=report(ROOT/'build/native-display-reuse-v103/validation.json');assert audit['all_rows_resolved']
    captures=report(ROOT/'build/native-roster-display-v54/validation.json')
    libpath=ROOT/'build/native-referee-fight-rows-host-v76/fight.so';bind(libpath);lib=C.CDLL(str(libpath));ptr=C.POINTER(C.c_ubyte)
    lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte
    lib.line.argtypes=[ptr,*([C.c_ubyte]*4)];lib.line.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    positions=shadow_addresses();totals=Counter();cases=[];digest=hashlib.sha256()
    for case in captures['cases']:
        match=case['match'];tag=f"m{match:02}-{case['profile']}";path=ROOT/'build/native-roster-display-v54'/case['snapshot_file'];bind(path,case['sha256']);snaps=unpack(path)
        rows=zlib.decompress(bind(ROOT/'build/native-display-reuse-v103'/(tag+'.rows.z')))
        assert struct.unpack_from('<4sHHH',rows)==(b'RU01',len(snaps),2,144);rows=rows[10:]
        assert len(rows)==len(snaps)*2*144*11
        image=array(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin'))
        state=[]
        for snap in snaps:
            m=metadata(snap);oam=snap[2048:2304];shadow=bytes(snap[at-8192] for at in positions);height=16 if m['control']&32 else 8
            assert lib.start(image,match,array(shadow));buffer=array(oam)
            high=bytes(lib.line(buffer,y,height,m['top_scroll'],m['bottom_scroll']) for y in range(80,224));assert all(h<2 for h in high)
            state.append((oam,shadow,m,high))
        counts=Counter();masks=bytearray();previous=None
        for index in case['fields']:
            if previous is not None:
                old_oam,old_shadow,old_meta,old_high=state[previous];oam,shadow,meta,high=state[index]
                mask=dirty_rows(old_oam,oam,old_shadow,shadow,old_meta,meta,old_high,high)
                packed=bytes(sum(mask[i*8+b]<<b for b in range(8)) for i in range(18));masks.extend(packed);digest.update(packed)
                counts['transitions']+=1;counts['dirty_rows_per_color']+=sum(mask);counts['clean_rows_per_color']+=144-sum(mask)
                for tired in (0,1):
                    old=rows[(previous*2+tired)*1584:(previous*2+tired+1)*1584]
                    new=rows[(index*2+tired)*1584:(index*2+tired+1)*1584]
                    for i in range(144):
                        same=old[i*11:i*11+11]==new[i*11:i*11+11]
                        assert mask[i] or same,dict(match=match,profile=case['profile'],previous=previous,current=index,y=i+80,tired=tired,old=old[i*11:i*11+11].hex(),new=new[i*11:i*11+11].hex(),old_meta=old_meta,new_meta=meta)
                        counts['checked_row_transitions']+=1;counts['proven_clean_rows']+=not mask[i];counts['conservatively_dirty_but_equal_rows']+=mask[i] and same
            previous=index
        artifact=a.output/(tag+'.mask.z');artifact.write_bytes(zlib.compress(bytes(masks),9));bind(artifact)
        totals.update(counts);cases.append(dict(match=match,profile=case['profile'],**dict(counts)))
        print('MASK',tag,'clean',counts['proven_clean_rows'],'/',counts['checked_row_transitions'],flush=True)
        (a.output/'progress.json').write_text(json.dumps(dict(totals=dict(totals),cases=cases),indent=2)+'\n')
    for path in (Path(__file__),ROOT/'tools/build_native_tile_storage.py',ROOT/'tools/capture_native_display.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,audit_only=True,ship_eligible=False,production_row_cache_implemented=False,original_ROM_captured_inputs=True,
        actual_AVR_execution=False,source_cache_lifetime_proved=False,epoch_failure_protocol_proved=False,timing_gate_proved=False,
        totals=dict(totals),cases=cases,result_sha256=digest.hexdigest(),source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('MASK VERIFIED',dict(totals),'digest',digest.hexdigest(),flush=True)

if __name__=='__main__':main()
