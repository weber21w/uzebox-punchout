#!/usr/bin/env python3
"""Compare original-CHR MMC2 reference pixels to independent Mesen PPU output.

Fixtures copy nametables/OAM from executed ROM captures or seeded stress cases.
The intermediate ROM only initializes PPU state; it does not run gameplay.
No Uzebox runtime, handoff, pacing, or native framebuffer claim is made here.
"""
import argparse,ctypes as C,hashlib,json,random,subprocess
from pathlib import Path
from native_ppu_fixture import run
from native_mapper_reference import render
from extract_chr_graphics import read_ines
from extract_palette_profiles import read_fight_profiles
from avr_tools import host_compiler

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--captures',nargs='+',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--samples',type=int,default=16);p.add_argument('--fuzz',type=int,default=64);a=p.parse_args()
    out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n');bindings={}
    def bind(path):
        raw=path.read_bytes();bindings[str(path.resolve())]=hashlib.sha256(raw).hexdigest();return raw
    (out/'uzebox.h').write_text('#pragma once\n#include <stdint.h>\ntypedef uint8_t u8;typedef uint16_t u16;\n')
    subprocess.run([host_compiler(),'-std=c99','-O2','-fPIC','-shared','-I'+str(out),'-I'+str(ROOT/'src'),
        str(ROOT/'src/PunchOutNativeMapper.c'),'-o',str(out/'mapper.so')],check=True)
    lib=C.CDLL(str(out/'mapper.so'));transfer=lib.PO_NativeMapper_Sprites
    transfer.argtypes=[C.POINTER(C.c_ubyte),C.c_ubyte,C.c_ubyte,C.c_ubyte];transfer.restype=C.c_ubyte
    native_cases=0;buffer=(C.c_ubyte*256)()
    def native_transfer(oam,y,height,state):
        nonlocal native_cases
        buffer[:]=oam;native_cases+=1
        return transfer(buffer,y,height,state)
    rom=read_ines(ROOT/'assets/punchout.nes');bind(ROOT/'assets/punchout.nes');profiles=read_fight_profiles(rom.prg)
    fixtures=[];labels=[]
    for folder in a.captures:
        data=json.loads(bind(folder/'contexts.json'));case_path=Path(data['source_case']);case=json.loads(bind(case_path))
        entry=bind(case_path.parent/case['entry_file']);height=entry[0x80];assert height in (8,16)
        samples=sorted({(f['context_index'],f['display_scroll']) for f in data['fields']})
        wanted=sorted({i*(len(samples)-1)//max(1,a.samples-1) for i in range(a.samples)})
        for i in wanted:
            index,scroll=samples[i];c=data['contexts'][index];ppu=bind(folder/c['ppu_file']);assert hashlib.sha256(ppu).hexdigest()==c['ppu_sha256']
            for mask in (10,30):
                fixtures.append(dict(ppu=ppu,oam=bytes(c['oam']),palette=bytes(profiles[case['match']].masked),
                    low_fe=c['low_fe'],high_fe=c['bank'],height=height,scroll=scroll,mask=mask))
                labels.append(dict(kind='original_ROM_context',source=str(folder),context=index,scroll=scroll,mask=mask,height=height))
    rng=random.Random(0x16_FD_FE_41)
    for i in range(a.fuzz):
        ppu=bytearray(rng.randbytes(2048));oam=bytearray(bytes([248,0,0,0])*64)
        for index in range(rng.randrange(1,33)):
            oam[index*4:index*4+4]=bytes((rng.choice((0,8,80,96,128,184,192,232,239,255)),
                rng.choice((253,254,255,rng.randrange(256))),rng.randrange(256),rng.choice((0,8,248,rng.randrange(256)))))
        fixture=dict(ppu=bytes(ppu),oam=bytes(oam),palette=bytes(profiles[0].masked),low_fe=rng.randrange(32),
                     high_fe=rng.randrange(1,4),height=16 if i%2 else 8,scroll=rng.randrange(256),mask=10 if i%3 else 30)
        fixtures.append(fixture);labels.append(dict(kind='seeded_fuzz',index=i,height=fixture['height'],mask=fixture['mask']))
    actual=run(fixtures,out/'mesen');rows=0;events=0;failures=[];hardware_differences=[]
    for index,(f,observed,label) in enumerate(zip(fixtures,actual,labels)):
        # Mesen explicitly forces dummy sprite fetches on prerender (PPU.cpp,
        # ProcessScanlineFirstCycle). Keep this verifier profile separate from
        # the hardware model's stale-secondary-OAM path. Never change runtime
        # behavior to match this emulator-specific first-line override.
        expected,trace=render(rom.chr_rom,f,prerender_dummy_override=True,sprite_transfer=native_transfer)
        different=[(i//256,i%256,x,y) for i,(x,y) in enumerate(zip(expected,observed)) if x!=y]
        if different:failures.append(dict(case=index,label=label,pixels=len(different),first=different[:16]))
        hardware,_=render(rom.chr_rom,f)
        hd=[i for i,(x,y) in enumerate(zip(hardware,observed)) if x!=y]
        if hd:
            # Any discrepancy outside the documented first-line override,
            # or in an actual captured-ROM context, remains a failure.
            explained=label['kind']=='seeded_fuzz' and all(i<256 for i in hd)
            hardware_differences.append(dict(case=index,pixels=len(hd),explained_by_prerender_override=explained))
            if not explained:failures.append(dict(case=index,label=label,unexplained_hardware_difference=len(hd)))
        rows+=240;events+=len(trace['sprite_events'])
    core=ROOT/'build/native-mesen-core-v41'
    subprocess.run(['git','-C',str(core),'diff','--quiet'],check=True)
    commit=subprocess.check_output(['git','-C',str(core),'rev-parse','HEAD'],text=True).strip()
    for path in (Path(__file__),ROOT/'tools/native_ppu_fixture.py',ROOT/'tools/native_mapper_reference.py',ROOT/'tools/native_mesen_frontend.c',ROOT/'src/PunchOutNativeMapper.c',ROOT/'src/PunchOutNativeMapper.h',ROOT/'tools/extract_chr_graphics.py',ROOT/'tools/extract_palette_profiles.py',core/'Libretro/mesen_libretro.so',core/'Core/MMC2.h',core/'Core/PPU.cpp',core/'Core/RawVideoFilter.cpp'):bind(path)
    for path,digest in bindings.items():assert hashlib.sha256(Path(path).read_bytes()).hexdigest()==digest
    (out/'cases.json').write_text(json.dumps(labels,indent=2)+'\n')
    report=dict(passed=not failures,component_only=True,runtime_integrated=False,ship_eligible=False,
        independent_emulator='Mesen Libretro',emulator_commit=commit,original_CHR_unchanged=True,uniform_scroll_only=True,
        uniform_sprite_mode_only=True,emulator_prerender_override_profile=True,
        hardware_model_firstline_discrepancies=hardware_differences,
        original_gameplay_CPU_executed_by_fixture=False,fixture_cases=len(fixtures),scanlines=rows,
        palette_pixels=rows*256,seed=0x16_FD_FE_41,seeded_fuzz_cases=a.fuzz,mapper_sprite_trigger_events=events,
        native_c_sprite_transfers=native_cases,
        failures=failures,source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('source_bindings','failures')},indent=2))
    if failures:print(json.dumps(failures[:5],indent=2));raise SystemExit(1)


if __name__=='__main__':main()
