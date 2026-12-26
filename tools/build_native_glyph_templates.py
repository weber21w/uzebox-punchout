#!/usr/bin/env python3
"""Build exact missing Mac strip rows from original CHR, retaining known IDs.

The output is a drawing-template component. Foreground priority/composition,
row-program allocation, final font relocation and the full target remain
separate gates. Reused entries are checked on the existing linked AVR font.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import subprocess
import sys

from capture_native_display import unpack
from extract_chr_graphics import read_ines
from extract_palette_profiles import NES_RGB, rgb_to_uzebox332
from pose_avr_test_cpu import load, run
from test_native_mac_composite_rows import program_for, REGS

ROOT=Path(__file__).resolve().parents[1]


def shape(points):
    left=min((p[0] for p in points),default=0)
    return tuple(sorted((x-left,color,bool(flag)) for x,color,flag in points)),left


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--extension',type=Path,required=True)
    p.add_argument('--captures',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path,digest=None):
        raw=path.read_bytes();actual=hashlib.sha256(raw).hexdigest();assert digest is None or actual==digest,path
        bindings[str(path.resolve())]=actual;return raw
    manifest=json.loads(bind(a.extension/'validation.json'));assert manifest['passed']
    for path,digest in manifest['source_bindings'].items():bind(Path(path),digest)
    extension=json.loads(bind(a.extension/'keys-extension.json'))
    source=ROOT/'build/native-mac-spi-176-rows-v36/functions.json';legacy=json.loads(bind(source))
    old_elf=ROOT/'build/native-components-avr-v42/Playable.elf';bind(old_elf);program,symbols=load(old_elf)
    reuse={}
    for index,function in enumerate(legacy):
        label=f'native_single_row_{index}'
        if label in symbols:
            key,left=shape(function['points']);reuse.setdefault(key,(index,left,label))
    rom=read_ines(ROOT/'assets/punchout.nes');bind(ROOT/'assets/punchout.nes')
    capture=bind(a.captures/'m00-defense.snapshots.z');initial=unpack(a.captures/'m00-defense.snapshots.z')[0]
    colors=[rgb_to_uzebox332(NES_RGB[v&63]) for v in initial[2304:2320]]
    assert colors[13:16]==[114,0,183]
    rows=[];new=[];new_ids={};maximum=0
    # The compiler's conventional empty entry is retained independently of
    # whether a newly observed strip happens to contain an empty fine row.
    _,ops,clocks=program_for([])
    new.append(dict(points=[],ops=ops,minimum_clocks=clocks,legacy_row=None));new_ids[()]=0
    rng=random.Random(0x4695420);reuse_cases=0;reused=0
    for ordinal,hx in enumerate(extension,manifest['original_classes']+1):
        key=bytes.fromhex(hx);flags,bank,n=key[:3]
        assert flags==0x8e,'This observed extension consists only of Mac palette-three strips'
        tiles=key[3:];assert len(tiles)==n
        for fine in range(8):
            points=[];tokens=[];high=(flags>>1)&1
            for col,tile in enumerate(tiles):
                at=(bank if high else 0)*4096+tile*16+fine;lo,hi=rom.chr_rom[at],rom.chr_rom[at+8]
                for dx in range(8):
                    bit=7-dx;value=(lo>>bit&1)|((hi>>bit&1)<<1);tokens.append(value)
                    if value:points.append((col*8+dx,colors[12+value],False))
                if tile in (253,254):high=tile-253
            normalized,left=shape(points);_,ops,clocks=program_for(normalized);maximum=max(maximum,clocks)
            item=dict(class_id=ordinal,fine=fine,width=n*8,tokens=bytes(tokens).hex(),left=left,
                points=points,minimum_clocks=clocks)
            if normalized in reuse:
                fid,old_left,label=reuse[normalized];assert symbols[label]<65536
                item.update(kind='existing',function_id=fid,label=label,left=left-old_left);reused+=1
                # Actual reused font instructions must preserve the exact
                # mask/positions, 77 clocks and mutable Mac color registers.
                for trial in range(4):
                    mem=bytearray(rng.randbytes(65536));before=bytes(mem);target=0x900
                    registers={reg:rng.randrange(256) for reg in REGS.values()}
                    if trial&1:registers[16]^=0x86
                    registers.update({3:0,4:target&255,5:target>>8,28:(target+item['left'])&255,29:(target+item['left'])>>8})
                    _,cycles,_,writes,_=run(program,symbols[label],mem,0,0,0,0,registers=registers,
                        preserved_registers=tuple(i for i in range(32) if i not in (21,26,27,30,31)))
                    assert cycles==77
                    expected=bytearray(before[target:target+224]);addresses=set()
                    for x,color,_ in points:expected[x]=registers[REGS[color]];addresses.add(target+x)
                    assert mem[target:target+224]==expected and set(writes)==addresses,(ordinal,fine,label)
                    reuse_cases+=1
            else:
                if normalized not in new_ids:
                    new_ids[normalized]=len(new)
                    new.append(dict(points=normalized,ops=ops,minimum_clocks=clocks,legacy_row=None))
                item.update(kind='new',function_id=new_ids[normalized])
            rows.append(item)
    (out/'rows.json').write_text(json.dumps(rows)+'\n');bind(out/'rows.json')
    (out/'functions.json').write_text(json.dumps(new)+'\n');bind(out/'functions.json')
    compiled=out/'compiled'
    subprocess.run([sys.executable,str(ROOT/'tools/compile_native_mac_rows.py'),'--catalog',str(out),
        '--output',str(compiled),'--steps','80'],check=True)
    report=json.loads(bind(compiled/'validation.json'));assert report['passed'] and report['row_clocks']==77
    assert report['functions']==len(new)
    for name in ('mac_rows.inc','rows.elf','rows.bin'):bind(compiled/name)
    for name in ('build_native_glyph_templates.py','compile_native_mac_rows.py','mac_row_compiler.py',
        'test_native_mac_composite_rows.py','pose_avr_test_cpu.py','extract_chr_graphics.py'):
        bind(ROOT/'tools'/name)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest,path
    result=dict(passed=True,component_only=True,runtime_integrated=False,ship_eligible=False,
        new_classes=len(extension),fine_rows=len(rows),old_rows_reused=reused,new_unique_rows=len(new)-1,
        existing_font_AVR_cases=reuse_cases,new_font_AVR_cases=report['cases'],row_clocks=77,
        maximum_unpadded_clocks=maximum,new_standalone_font_bytes=report['drawing_bytes'],
        original_CHR_geometry_exact=True,variable_Mac_colors_preserved=True,foreground_priority_composition_verified=False,
        row_program_allocation_complete=False,full_target_flash_fit_verified=False,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS missing glyph templates',len(rows),'fine rows;',reused,'reused;',len(new)-1,'new shapes',flush=True)


if __name__=='__main__':main()
