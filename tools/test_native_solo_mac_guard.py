#!/usr/bin/env python3
"""Fuzz exact overlay admission, preserving all pre-existing accepted plans."""
import argparse
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import struct

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(exist_ok=True,parents=True);bindings={}
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,expected=None):
        raw=path.read_bytes();h=hashlib.sha256(raw).hexdigest();assert expected is None or expected==h,path
        assert bindings.get(str(path.resolve()),h)==h,path
        bindings[str(path.resolve())]=h;return raw
    def report(path):
        v=json.loads(bind(path));assert v['passed'],path
        for path,h in v['source_bindings'].items():bind(Path(path),h)
        return v
    old=ROOT/'build/native-fight-rows-host-v70';new=ROOT/'build/native-fight-rows-overlay-host-v71'
    baseline=report(old/'validation.json');candidate=report(new/'validation.json')
    assert baseline['coverage_audit'] and candidate['all_sampled_rows_resolved'] and candidate['solo_Mac_overlay']
    choices=json.loads(bind(ROOT/'build/native-solo-mac-font-v71/choices.json'))
    loc=json.loads(bind(ROOT/'build/native-solo-mac-font-v71/locations.json'))
    by_key={(c['class_id'],c['fine']):c for c in choices};gids=sorted({c['class_id'] for c in choices})
    ptr=C.POINTER(C.c_ubyte);libraries=[C.CDLL(str(d/'fight.so')) for d in (old,new)]
    for lib in libraries:
        lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte
        lib.resolve.argtypes=[ptr,ptr,C.c_uint16,ptr];lib.resolve.restype=C.c_ubyte
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    def get(lib,key,fg):
        buf=array(b'\xa5'*18);key_buf=array(key);fg_buf=array(fg)
        ok=lib.resolve(key_buf,fg_buf,len(fg),C.cast(C.byref(buf,1),ptr))
        assert bytes(key_buf)==key and bytes(fg_buf)==fg
        assert buf[0]==buf[17]==165
        if not ok:assert bytes(buf)==b'\xa5'*18;return None
        return bytes(buf[1:17])
    rng=random.Random(0x4697102);cases=preserved=overlays=rejected=empty_headers=front_rejections=replaced=0
    for match in range(14):
        image=array(bind(ROOT/f'build/native-foreground-cache-allocated-v67/fight-{match:02}.bin'))
        for lib in libraries:assert lib.start(image,match,array(bytes(211)))
        for trial in range(512):
            gid=rng.choice(gids);fine=rng.randrange(8);origin=rng.randrange(9,17);scroll=rng.randrange(128,225)
            ref=0;ro=0;fg=bytearray((match,scroll))
            if trial%17:
                for _ in range(rng.randrange(1,9)):
                    fg+=bytes((rng.randrange(32),rng.randrange(256),rng.randrange(8),rng.randrange(8)*32|rng.randrange(4),rng.randrange(9,240)))
            else:empty_headers+=1
            if trial%19==0:gid=244
            if trial%23==0:fine=8
            if trial%29==0:origin=rng.choice((0,8,17,255))
            if trial%31==0:ref=1;ro=16
            if trial%37==0:fg[0]=(match+1)%14
            if trial%41==0 and len(fg)>2:fg[5]|=4
            key=struct.pack('<HHBBB',gid,ref,fine,origin,ro);fg=bytes(fg)
            # The candidate's explicit empty header carries a real viewport;
            # the pre-existing lookup receives its equivalent canonical zero.
            previous=get(libraries[0],key,fg if len(fg)>2 else b'') if fg[0]==match else None
            actual=get(libraries[1],key,fg)
            choice=by_key.get((gid,fine));safe=bool(choice and not ref and not ro and 9<=origin<=16 and fg[0]==match)
            front_overlap=False
            if safe:
                left=(origin*8&255)+176-scroll;right=left+choice['width'];safe=left>=-8 and right<=216
                for at in range(2,len(fg),5):
                    x=fg[at+4]-16
                    malformed=fg[at]>31 or fg[at+2]>7 or fg[at+3]&28 or not 8<fg[at+4]<240
                    front_overlap |= not(fg[at+3]&32) and x<right and x+8>left
                    if malformed or front_overlap:safe=False
            if safe:
                pc=choice['pc'];x=choice['x']+8;dual=choice['dual']
                expected=struct.pack('<IIHHBBBB',0,0,loc['bridge_word'] if dual else pc,pc if dual else 0,
                    x,x if dual else 0,0,6 if dual else 2)
                assert actual==expected,(match,trial,'overlay');overlays+=1;replaced+=previous is not None
            elif previous is not None:
                assert actual==previous,(match,trial,'changed composed plan');preserved+=1
            else:
                assert actual is None,(match,trial,'unsafe overlay');rejected+=1
                front_rejections+=bool(front_overlap)
            cases+=1
        print('PASS overlay guard fuzz',match,cases,flush=True)
    # No viewport means no new overlay. The original blank-FG behavior remains
    # byte-exact instead of silently assuming canonical scroll176.
    for failure in baseline['failures'][:128]:
        match=failure['match'];image=array(bind(ROOT/f'build/native-foreground-cache-allocated-v67/fight-{match:02}.bin'))
        for lib in libraries:assert lib.start(image,match,array(bytes(211)))
        key=bytes.fromhex(failure['independent_key'])
        assert get(libraries[1],key,b'')==get(libraries[0],key,b'')
    for path in (Path(__file__),ROOT/'src/NativeSoloMacGuard.c',ROOT/'src/NativeSoloMac.h'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        profiles=14,seed=0x4697102,cases=cases,pre_existing_plans_preserved=preserved,
        pre_existing_plans_replaced_by_exact_overlay=replaced,
        exact_new_overlays=overlays,atomic_rejections=rejected,front_overlap_rejections=front_rejections,
        explicit_empty_foreground_headers=empty_headers,canonical_empty_comparisons=128,
        independent_python_bounds_and_priority=True,ROM_execution=False,whole_bout_pacing_verified=False,
        source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS guard fuzz',cases,'old',preserved,'new',overlays,'rejected',rejected,flush=True)


if __name__=='__main__':main()
