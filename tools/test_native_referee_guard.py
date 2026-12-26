#!/usr/bin/env python3
"""Deterministically fuzz referee priority/geometry and preserve old plans.

The oracle uses original CHR model points, real per-match heavy source
origins, and NES sprite priority/coordinates. No snapshot/frame whitelist.
Only immutable lookup+admission/row conversion are tested here; this is not
a new original-ROM gameplay run or a whole-game deadline proof.
"""
import argparse,ctypes as C,hashlib,json,random,struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--trials-per-match',type=int,default=1024);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);bindings={}
    (a.output/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    def bind(path,h=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert h is None or h==actual,path
        assert bindings.get(str(path.resolve()),actual)==actual,path;bindings[str(path.resolve())]=actual;return raw
    old=ROOT/'build/native-collected-fight-rows-host-v75';new=ROOT/'build/native-referee-fight-rows-host-v76';font=ROOT/'build/native-referee-font-v76'
    for folder in (old,new,font):
        v=json.loads(bind(folder/'validation.json'));assert v['passed']
        for path,h in v['source_bindings'].items():bind(Path(path),h)
    models={(m['class_id'],m['fine']):m for m in json.loads(bind(ROOT/'build/native-referee-representation-audit-v74/models.json'))}
    choices={(m['class_id'],m['fine']):m for m in json.loads(bind(font/'choices.json'))};loc=json.loads(bind(font/'locations.json'))
    ptr=C.POINTER(C.c_ubyte)
    def array(raw):return (C.c_ubyte*len(raw)).from_buffer_copy(raw)
    libraries=[]
    for folder in (old,new):
        lib=C.CDLL(str(folder/'fight.so'));bind(folder/'fight.so')
        lib.start.argtypes=[ptr,C.c_ubyte,ptr];lib.start.restype=C.c_ubyte
        lib.resolve.argtypes=[ptr,ptr,C.c_uint16,ptr];lib.resolve.restype=C.c_ubyte;libraries.append(lib)
    lib=libraries[1];lib.adapt.argtypes=[ptr,C.c_ubyte,C.c_ubyte,C.c_ubyte,C.c_uint16,C.c_ubyte,ptr];lib.adapt.restype=C.c_ubyte
    def resolve(lib,key,fg):
        kb=array(key);fb=array(fg);out=array(b'\xa5'*18)
        ok=lib.resolve(kb,fb,len(fg),C.cast(C.byref(out,1),ptr))
        assert bytes(kb)==key and bytes(fb)==fg and out[0]==out[-1]==165
        if not ok:assert bytes(out)==b'\xa5'*18;return None
        return bytes(out[1:-1])
    def adapt(raw,origin,scroll,tired,rid,x=88,expected=True):
        rb=array(raw);out=array(b'\xa5'*13)
        ok=lib.adapt(rb,origin,scroll,tired,rid,x,C.cast(C.byref(out,1),ptr))
        assert bool(ok)==expected and bytes(rb)==raw and out[0]==out[-1]==165
        if not ok:assert bytes(out)==b'\xa5'*13;return None
        return bytes(out[1:-1])
    rng=random.Random(0x4697602);cases=selected=light=heavy=preserved=rejected=front_rejects=behind=malformed=linear_wrap_rejects=invalid_rows=0
    by_match=[];row_keys=sorted(models)
    for match in range(14):
        image=bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.bin')
        layout=json.loads(bind(ROOT/f'build/native-referee-ready-allocated-v75/fight-{match:02}.json'))
        data=array(image);shadow=array(bytes(211));zero=struct.unpack_from('<I',image,32792)[0]
        stream=b''.join(image[s['address']:s['address']+s['bytes']] for s in layout['native_row_lookup']['segments']);blank=struct.unpack_from('<H',stream,16)[0]
        sources={(r['class_id'],r['fine']):r for r in layout['referee_sources']['rows']}
        group_light=group_heavy=0
        for trial in range(len(row_keys)+a.trials_per_match):
            structured=trial<len(row_keys)
            glyph,fine=row_keys[trial] if structured else rng.choice(row_keys)
            model=models[glyph,fine];choice=choices[glyph,fine];mac=mo=0;origin=rng.choice((*range(8),*range(16,33)));scroll=rng.randrange(256)
            if structured:origin=16;scroll=176
            source=sources.get((glyph,fine));relative=source['x'] if source else model['left'];span=64 if source else model['span']
            left=origin*8+relative+8+176-scroll;right=left+span
            # Exercise empty headers and both priorities at exact rectangle
            # boundaries as well as randomized multi-sprite ownership keys.
            fg=bytearray((match,scroll));n=0 if trial%5==0 or source and trial%2==0 else rng.randrange(1,10)
            if trial%67==0:n=61
            if structured:n=0
            for i in range(n):
                x=rng.randrange(9,240);attr=rng.randrange(8)*32|rng.randrange(4)
                if i==0 and 9<=left+8<240 and span:
                    x=left+8
                    if trial%4==0:attr|=32
                    elif trial%4==1:attr&=~32
                    elif trial%4==2:x=max(9,min(239,left))
                    else:x=max(9,min(239,right+8))
                fg+=bytes((rng.randrange(32),rng.randrange(256),rng.randrange(8),attr,x))
            if not structured:
                if trial%41==0:mac=rng.randrange(1,244);mo=rng.randrange(9,17)
                if trial%43==0:origin=rng.choice((8,15,33,255))
                if trial%47==0:fg[0]=(match+1)%14
                if trial%53==0:fine=8
                if trial%59==0:mo=1
                if trial%61==0:glyph=244
                if trial%71==0 and len(fg)>2:fg[5]|=4
                if trial%73==0:fg=fg[:-1]
                if trial%79==0:fg=bytearray()
            key=struct.pack('<HHBBB',mac,glyph,fine,mo,origin);fg=bytes(fg)
            for library in libraries:assert library.start(data,match,shadow)
            previous=resolve(libraries[0],key,fg);actual=resolve(lib,key,fg)
            valid=bool(not mac and not mo and (glyph,fine) in models and (origin<=7 or 16<=origin<=32) and
                len(fg)>=2 and len(fg)<=307 and (len(fg)-2)%5==0 and fg[0]==match)
            front=False
            if valid:
                model=models[glyph,fine];source=sources.get((glyph,fine))
                relative=source['x'] if source else model['left'];span=64 if source else model['span']
                left=origin*8+relative+8+176-fg[1];right=left+span
                for at in range(2,len(fg),5):
                    if fg[at]>31 or fg[at+2]>7 or fg[at+3]&28 or not 8<fg[at+4]<240:valid=False;malformed+=1;break
                    x=fg[at+4]-8
                    front|=not(fg[at+3]&32) and span>0 and x<right and x+8>left
                if valid and (left<0 or left>224):
                    # Explicitly count cases that an8-bit wrap could place
                    # on the other edge even though the real glyph is out.
                    wrapped=((origin*8+relative+8)&255)+176-fg[1]
                    linear_wrap_rejects+=0<=wrapped and wrapped+span<=224
                    valid=False
                if source:valid&=len(fg)==2 and 16<=left<=143
                else:
                    right=min(right,224)
                    front=any(not(fg[at+3]&32) and right>left and fg[at+4]-8<right and fg[at+4]>left for at in range(2,len(fg),5))
                    if valid and front:front_rejects+=1
                    valid&=not front
            if valid:
                assert actual is not None and actual[15]&32,(match,trial,'missed admissible referee')
                selected+=1
                if source:
                    want=struct.pack('<IIHHBBBB',source['record'],source['record'],0,0,0,0,source['x']&255,33)
                    output=struct.pack('<IHHBBB',source['record'],blank,blank,left,88,88);heavy+=1;group_heavy+=1
                else:
                    choice=choices[glyph,fine];visible=min(model['span'],224-left)
                    skipped=sum(x-model['left']>=visible for x,_ in model['points'])
                    value=choice['value']+skipped;want=struct.pack('<IIHHBBBB',0,0,0,value,model['left'],visible,skipped,32)
                    output=struct.pack('<IHHBBB',zero,loc['bridge_words'][min(skipped,3)],value,72,left,left if skipped<3 else 2*(skipped-3));light+=1;group_light+=1
                    behind+=any(fg[at+3]&32 for at in range(2,len(fg),5))
                assert actual==want,(match,trial,'selected program')
                assert adapt(actual,origin,fg[1],trial&1,zero)==output
                # An unrecognized internal flag is never a runnable drawing.
                bad=bytearray(actual);bad[15]|=64;adapt(bytes(bad),origin,fg[1],0,zero,expected=False);invalid_rows+=1
            else:
                assert actual==previous,(match,trial,'unsafe selection replaced original plan')
                preserved+=previous is not None;rejected+=actual is None
            cases+=1
        by_match.append(dict(match=match,light=group_light,heavy=group_heavy));print('PASS referee admission fuzz',by_match[-1],flush=True)
    assert selected and heavy and light and preserved and rejected and front_rejects and behind and linear_wrap_rejects
    for path in (Path(__file__),ROOT/'src/NativeRefereeGuard.c',ROOT/'src/NativeReferee.h',ROOT/'tools/test_native_referee_fight_rows.py'):bind(path)
    for path,h in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==h,path
    v=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        deterministic_seed=0x4697602,cases=cases,profiles=14,selected=selected,light_rows=light,heavy_rows=heavy,
        all_class_fine_match_admissions=14*len(row_keys),randomized_cases=14*a.trials_per_match,
        preserved_old_plans=preserved,rejected=rejected,front_overlap_rejections=front_rejects,behind_sprite_admissions=behind,
        malformed_sprite_rejections=malformed,linear_wraparound_rejections=linear_wrap_rejects,invalid_program_rows=invalid_rows,
        exact_live_coordinates_and_source_IDs=True,all_inputs_and_failure_outputs_unchanged=True,
        source_replacement_requires_explicit_empty_foreground=True,whole_game_state_coverage_verified=False,
        cases_by_match=by_match,source_bindings=bindings)
    (a.output/'validation.json').write_text(json.dumps(v,indent=2)+'\n')


if __name__=='__main__':main()
