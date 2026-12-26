#!/usr/bin/env python3
"""Append Mac programs to NR52 without changing any existing decoded operand.

The drawing addresses are bound to an explicit row-calibration overlay, not
a complete game link. Production selection requires the extended guarded
lookup and a final whole-target link/relocation and raster/timing proof.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from avr_tools import tool
from build_native_packed_layout import holes
from native_row_predict import encode,decode
from pose_avr_test_cpu import load

ROOT=Path(__file__).resolve().parents[1]


def font_end(program,entries):
    pending=list(entries);seen=set()
    while pending:
        at=pending.pop()
        if at in seen:continue
        seen.add(at);op,args,size,target=program[at]
        assert op!='icall' and not op.startswith('br'),('Unexpected drawing control flow',at,op)
        if op=='ijmp':
            # A dual-A entry hands off to its caller-selected B entry in
            # r24:r25. All calibrated A and B entries seed this traversal.
            assert program[at-2][:2]==('movw',['r30','r24'])
            continue
        if op in ('jmp','rjmp','call','rcall'):
            assert target is not None;pending.append(target)
        if op not in ('ret','jmp','rjmp'):pending.append(at+size)
    return max(at+program[at][2] for at in seen)


def expand(raw,keys,rows,old_symbols,new_symbols):
    assert raw[:4]==b'NR52' and raw[19]==1
    old=raw[20:];classes=struct.unpack_from('<H',raw,6)[0];assert classes==214
    total=len(keys);delta=3*(total-classes);dictionary=struct.unpack_from('<H',raw,14)[0]
    word=lambda at:struct.unpack_from('<H',old,at)[0]
    result=bytearray(2*(total+1))
    result+=old[2*(classes+1):3*(classes+1)]
    for hx in keys[classes:]:
        key=bytes.fromhex(hx);assert key[0]==0x8e and len(key)==3+key[2]
        result.append(64|key[2])
    result+=old[dictionary:]
    def moved(pointer):return pointer if pointer in (0,32767) else pointer+delta
    # Every pointer in the retained region is relocated. Encoded vectors are
    # not touched, so old font PCs and direct TR47 IDs remain byte-exact.
    for index in range(1,raw[18]+1):
        struct.pack_into('<H',result,dictionary+delta+2*index,moved(word(dictionary+2*index)))
    seen=set()
    for root in range(classes+1):
        pointer=word(root*2)
        if pointer&32768:new=32768|moved(pointer&32767)
        else:
            new=moved(pointer)
            if pointer and pointer not in seen:
                seen.add(pointer);at=pointer+1
                for _ in range(old[pointer]):
                    other=old[at];at+=1+2*(other==255)
                    flags=old[at];at+=1+bool(flags&1)+bool(flags&2)+bool(flags&4)
                    struct.pack_into('<H',result,at+delta,moved(word(at)));at+=2
                    if flags&8:struct.pack_into('<H',result,at+delta,moved(word(at)));at+=2
        struct.pack_into('<H',result,root*2,new)
    models={(r['class_id'],r['fine']):r for r in rows};programs=[]
    for gid in range(classes+1,total+1):
        vector=[]
        for fine in range(8):
            row=models[gid,fine]
            pc=old_symbols[row['label']] if row['kind']=='existing' else new_symbols[f"native_mac_row_{row['function_id']}"]
            assert pc%2==0 and 0<pc//2<16384
            value=dict(ko=False,spi=None,draws=[(pc//2,row['left']&255)])
            vector.append(value);programs.append(dict(class_id=gid,fine=fine,**value))
        coded=encode(vector);assert decode(coded,8)==vector and len(coded)<63
        struct.pack_into('<H',result,gid*2,32768|len(result));result+=bytes((len(coded),))+coded
    assert len(result)<32767
    header=bytearray(raw[:20]);struct.pack_into('<H',header,6,total)
    struct.pack_into('<H',header,8,len(result));struct.pack_into('<H',header,14,dictionary+delta)
    return bytes(header)+result,programs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('layouts','templates','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    layouts=json.loads(bind(a.layouts/'validation.json'));assert layouts['passed'] and layouts['total_classes']==243
    templates=json.loads(bind(a.templates/'validation.json'));assert templates['passed']
    for report in (layouts,templates):
        for path,digest in report['source_bindings'].items():bind(Path(path),digest)
    keys=json.loads(bind(a.layouts/'keys.json'));rows=json.loads(bind(a.templates/'rows.json'))
    old_elf=ROOT/'build/native-components-avr-v42/Playable.elf';bind(old_elf)
    old_program,old_symbols=load(old_elf)
    plans=json.loads(bind(ROOT/'build/native-row-dispatch-v53/plans.json'))
    entry_names={plan[k] for plan in plans for k in ('a_entry','b_entry') if plan[k]}
    old_font_end=font_end(old_program,[old_symbols[name] for name in entry_names])
    extension_base=(old_font_end+255)&~255
    # The calibration overlay retains old drawing PCs; it is not a whole
    # frontend ELF and never supplies a production flash-fit claim.
    new_elf=out/'extension.elf';source=a.templates/'compiled/mac_rows.inc';bind(source)
    subprocess.run([tool('avr-gcc'),'-mmcu=atmega644','-nostdlib','-x','assembler-with-cpp',
        f'-Wl,-Ttext={extension_base:#x}',str(source),'-o',str(new_elf)],check=True)
    bind(new_elf);_,new_symbols=load(new_elf)
    cases=[];all_programs=None
    for case in layouts['cases']:
        match=case['match'];layout=json.loads(bind(a.layouts/f'fight-{match:02}.json'))
        original=bind(a.layouts/f'fight-{match:02}.bin',case['sha256']);image=bytearray(original)
        parts=layout['native_row_lookup']['segments'];raw=b''.join(original[s['address']:s['address']+s['bytes']] for s in parts)
        assert hashlib.sha256(raw).hexdigest()==layout['native_row_lookup']['stream_sha256']
        expanded,programs=expand(raw,keys,rows,old_symbols,new_symbols)
        if all_programs is None:all_programs=programs
        assert all_programs==programs
        old_regions=list(layout['regions'])
        removed=[r for r in old_regions if r['name'].startswith('native_row_lookup_')]
        layout['regions']=[r for r in layout['regions'] if r not in removed]
        segments=[];at=0
        for lo,hi in sorted(holes(layout['regions']),key=lambda s:(-(s[1]-s[0]),s[0])):
            n=min(hi-lo,len(expanded)-at)
            if n<=0:continue
            image[lo:lo+n]=expanded[at:at+n];segments.append(dict(logical=at,address=lo,bytes=n))
            layout['regions'].append(dict(name=f'native_row_lookup_{len(segments)-1}',address=lo,bytes=n));at+=n
            if at==len(expanded):break
        assert at==len(expanded) and len(segments)<=6,(match,'NR52 allocation',at,len(expanded),len(segments))
        directory=b'NR52'+struct.pack('<HBH',704,len(segments),len(expanded))
        for part in segments:directory+=part['address'].to_bytes(3,'little')+struct.pack('<H',part['bytes'])
        extra=layout['fixed_addresses']['extra'];assert len(directory)<=39
        image[extra+398:extra+437]=directory.ljust(39,b'\0')
        allowed=set(range(extra+398,extra+437))
        for r in [*removed,*[r for r in layout['regions'] if r not in old_regions]]:
            allowed.update(range(r['address'],r['address']+r['bytes']))
        assert all(x==y or i in allowed for i,(x,y) in enumerate(zip(original,image)))
        ordered=sorted(layout['regions'],key=lambda r:r['address'])
        assert all(x['address']+x['bytes']<=y['address'] for x,y in zip(ordered,ordered[1:]))
        assert b''.join(image[s['address']:s['address']+s['bytes']] for s in segments)==expanded
        layout['used_bytes']=sum(r['bytes'] for r in layout['regions']);layout['free_bytes']=131072-layout['used_bytes']
        layout['sha256']=hashlib.sha256(image).hexdigest()
        layout['native_row_lookup'].update(segments=segments,directory_bytes=len(directory),stream_bytes=len(expanded),
            stream_sha256=hashlib.sha256(expanded).hexdigest(),classes=243,required_lookup='PO_NativeRowExtended_Find',
            drawing_addresses='row-calibration overlay; final frontend relocation required')
        for name,raw in ((f'fight-{match:02}.bin',image),(f'lookup-{match:02}.bin',expanded),
            (f'fight-{match:02}.json',(json.dumps(layout,indent=2)+'\n').encode())):
            (out/name).write_bytes(raw);bind(out/name)
        cases.append(dict(match=match,sha256=layout['sha256'],free_bytes=layout['free_bytes'],
            stream_bytes=len(expanded),old_stream_bytes=sum(s['bytes'] for s in parts),segments=len(segments)))
        print('PASS extended NR52 allocation',match,len(expanded),'bytes, free',layout['free_bytes'],flush=True)
    (out/'new-programs.json').write_text(json.dumps(all_programs)+'\n');bind(out/'new-programs.json')
    for path in (Path(__file__),ROOT/'src/PunchOutNativeRowExtended.c',ROOT/'src/PunchOutNativeRowExtended.h',
        ROOT/'tools/native_row_predict.py',ROOT/'tools/build_native_packed_layout.py'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    report=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,production_selected=False,
        image_ABI='PN52',metadata_format='NR52',total_classes=243,new_row_programs=len(all_programs),
        old_drawing_and_record_operands_preserved=True,required_lookup='PO_NativeRowExtended_Find',
        font_addresses_final=False,full_target_flash_fit_verified=False,
        old_drawing_reachable_end=old_font_end,calibration_extension_base=extension_base,
        minimum_free_bytes=min(c['free_bytes'] for c in cases),cases=cases,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':main()
