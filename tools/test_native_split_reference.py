#!/usr/bin/env python3
"""Execute the original sprite-zero routine against captured fight PPU/OAM.

The intermediate fixture retains original fixed bank13 and CHR, calls A09A,
and checks the current port's 240x232 source crop against the fetch reference.
This verifies the viewport boundary, not the live Uzebox frontend or handoff.
The intermediate row's exact CPU fine-X transition pixel is not modeled; any
visible crop mismatch is a failure, and full-frame differences are recorded.
"""
import argparse,ctypes as C,hashlib,json,random,subprocess
from pathlib import Path
from avr_tools import host_compiler
from native_mapper_reference import render
from native_ppu_fixture import run
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',nargs='+',type=Path,required=True)
    p.add_argument('--samples',type=int,default=16);p.add_argument('--fuzz',type=int,default=512)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    rom=read_ines(ROOT/'assets/punchout.nes');bind(ROOT/'assets/punchout.nes');profiles=read_fight_profiles(rom.prg)
    fixtures=[];labels=[]
    for folder in a.captures:
        data=json.loads(bind(folder/'contexts.json'));cp=Path(data['source_case']);case=json.loads(bind(cp))
        entry=bind(cp.parent/case['entry_file']);height=entry[0x80];assert height in (8,16)
        pairs=sorted({(f['context_index'],f['display_scroll']) for f in data['fields']})
        for i in sorted({j*(len(pairs)-1)//max(1,a.samples-1) for j in range(a.samples)}):
            index,scroll=pairs[i];c=data['contexts'][index];ppu=bind(folder/c['ppu_file'])
            assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            assert c['oam'][0]==93 and c['oam'][3]==252,'Unverified sprite-zero position'
            fixtures.append(dict(ppu=ppu,oam=bytes(c['oam']),palette=bytes(profiles[case['match']].masked),
                low_fe=c['low_fe'],high_fe=c['bank'],height=height,scroll=entry[0x13],
                bottom_scroll=scroll,split_after_row=95,mask=30))
            labels.append(dict(kind='original_ROM_context',source=str(folder),context=index,height=height,
                top_scroll=entry[0x13],bottom_scroll=scroll))
    rng=random.Random(0xA09A41);captured=len(fixtures)
    pools={height:[i for i,f in enumerate(fixtures) if f['height']==height] for height in sorted({f['height'] for f in fixtures})}
    heights=sorted(pools);scrolls=list(range(256));rng.shuffle(scrolls)
    for i in range(a.fuzz):
        height=heights[i%len(heights)];base=rng.choice(pools[height])
        f=dict(fixtures[base],bottom_scroll=scrolls[(i//len(heights))%256])
        fixtures.append(f);labels.append(dict(kind='seeded_lower_scroll',source_case=base,bottom_scroll=f['bottom_scroll']))
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-I'+str(out),'-I'+str(ROOT/'src'),
        str(ROOT/'src/PunchOutNativeMapper.c'),'-o',str(out/'mapper.so')],check=True)
    lib=C.CDLL(str(out/'mapper.so'));transfer=lib.PO_NativeMapper_Sprites
    transfer.argtypes=[C.POINTER(C.c_ubyte),C.c_ubyte,C.c_ubyte,C.c_ubyte];transfer.restype=C.c_ubyte
    buffer=(C.c_ubyte*256)();native_cases=0
    def native_transfer(oam,y,height,state):
        nonlocal native_cases
        buffer[:]=oam;native_cases+=1;return transfer(buffer,y,height,state)
    actual=run(fixtures,out/'mesen',original_split=True)
    failures=[];outside=[];full_exact=0
    for index,(f,observed) in enumerate(zip(fixtures,actual)):
        expected,_=render(rom.chr_rom,f,prerender_dummy_override=True,sprite_transfer=native_transfer)
        different=[at for at,(x,y) in enumerate(zip(expected,observed)) if x!=y]
        crop=[at for at in different if at//256<232 and 8<=at%256<248]
        if crop:failures.append(dict(case=index,label=labels[index],pixels=len(crop),
            first=[dict(y=at//256,x=at%256,expected=expected[at],observed=observed[at]) for at in crop[:16]]))
        if different:
            outside.append(dict(case=index,pixels=len(different),rows=sorted({at//256 for at in different}),
                entirely_outside_port_crop=not crop))
        else:full_exact+=1
    core=ROOT/'build/native-mesen-core-v41';subprocess.run(['git','-C',str(core),'diff','--quiet'],check=True)
    for path in (Path(__file__),ROOT/'tools/native_mapper_reference.py',ROOT/'tools/native_ppu_fixture.py',
        ROOT/'tools/native_mesen_frontend.c',ROOT/'src/PunchOutNativeMapper.c',ROOT/'src/PunchOutNativeMapper.h',
        ROOT/'tools/extract_chr_graphics.py',ROOT/'tools/extract_palette_profiles.py',
        core/'Libretro/mesen_libretro.so',core/'Core/PPU.cpp',core/'Core/MMC2.h',out/'mesen/execution.json',out/'mesen/states.bin'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    (out/'cases.json').write_text(json.dumps(labels,indent=2)+'\n')
    report=dict(passed=not failures,component_only=True,runtime_integrated=False,ship_eligible=False,
        original_sprite_zero_routine_executed=True,original_fixed_bank_13_unchanged=True,original_CHR_unchanged=True,
        whole_game_CPU_executed=False,native_469_handoff_verified=False,whole_bout_pacing_verified=False,
        independent_emulator='Mesen Libretro',emulator_commit=subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip(),
        fixture_cases=len(fixtures),captured_cases=captured,seed=0xA09A41,seeded_scroll_cases=a.fuzz,
        sprite_heights=sorted({f['height'] for f in fixtures}),top_scrolls=sorted({f['scroll'] for f in fixtures}),
        lower_scrolls=len({f['bottom_scroll'] for f in fixtures}),
        lower_scrolls_per_sprite_height={height:len({f['bottom_scroll'] for f in fixtures if f['height']==height}) for height in heights},
        exact_port_source_crop=[8,0,248,232],exact_crop_palette_pixels=len(fixtures)*240*232,
        full_frame_exact_cases=full_exact,full_frame_differences=outside,
        intermediate_row_fine_X_transition_pixel_modeled=False,native_c_sprite_transfers=native_cases,
        failures=failures,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','full_frame_differences')},indent=2))
    if failures:raise SystemExit(1)


if __name__=='__main__':main()
