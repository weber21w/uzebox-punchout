#!/usr/bin/env python3
"""Run native core + OAM + Mac tile consumer against complete ROM NMIs.

The host frontend owns test buffers; it is not an AVR renderer or resident
allocation. RAM/OAM/tile shadow are seeded once from the original entrance,
then never resynchronized. Both completed working OAM and early DMA-visible
OAM/mapper/scroll/Mac nametable shadow are checked every field.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import host_compiler
from capture_native_mac_contexts import live_entry
import fuzz_fight_states as fuzz
from fuzz_mac_motion import configure_fields
from nes_fight_reference import NesFight

ROOT = Path(__file__).resolve().parents[1]


def build(out, seed_layouts=None, resident_reads=False):
    fuzz.O = out
    flags = ['-DPO_ROM_MAC_MOTION=1', '-DPO_ROM_OPP_PATTERN=1']
    fuzz.build(flags)
    if seed_layouts:
        stub = out/'uzebox.h'
        stub.write_text(stub.read_text()+'\ntypedef uint32_t u32;\n'
            'typedef int8_t s8;typedef int16_t s16;typedef int32_t s32;\n')
    replay = (out/'replay.c').read_text()
    replay = replay.replace('#include "Core.c"', '#include "Core.c"\n'
        'extern unsigned char video_entry[2048],video_ppu[2048],video_working[256],video_present[260];\n')
    replay = replay.replace(' PO_Init(&c);', '''
 memcpy(video_entry,e,2048);
 FILE *ppu_seed=fopen(argv[3],"rb");assert(ppu_seed);
 assert(fread(video_ppu,1,2048,ppu_seed)==2048);fclose(ppu_seed);
 PO_Init(&c);''')
    needle = 'fwrite(c.ram,1,2048,stdout);'
    assert replay.count(needle) == 1
    replay = replay.replace(needle, needle+'''
 fwrite(video_working,1,256,stdout);fwrite(video_present,1,260,stdout);
 for(unsigned a=0x2000;a<0x2800;++a){
  unsigned char slot=PO_NativeTiles_ShadowIndex(a);
  if(slot!=255)putchar(video_ppu[a-0x2000]);
 }
''')
    # Shadow indices are not ordered by PPU address: comparison uses the same
    # explicit address list, rather than assuming sequential 0..210 order.
    replay = '#include <string.h>\n#include "PunchOutNativeTiles.h"\n#include "PunchOutNativeTileStorage.h"\n'+replay
    if seed_layouts:
        replay = replay.replace('#include "Core.c"', '#include "Core.c"\nextern unsigned char video_image[131072];')
        replay = replay.replace(' PO_Init(&c);', '''
 FILE *seed_image=fopen(argv[4],"rb");assert(seed_image);
 assert(fread(video_image,1,131072,seed_image)==131072);fclose(seed_image);
 /* Load the selected profile only; the resident image cannot serve Joe first. */
 memset(&c,0,sizeof(c));c.rng=0x5D;''')
    if resident_reads:
        begin = replay.index('static unsigned char movement_prg[131072];')
        end = replay.index('static PunchOutCore c;', begin)
        replay = replay[:begin]+replay[end:]
        begin = replay.index(' FILE *movement_rom=')
        end = replay.index(' unsigned char e[2048];', begin)
        replay = replay[:begin]+replay[end:]
        replay = replay.replace('#include "Core.c"', '#include "Core.c"\n'
            'extern volatile u8 po_opponent,po_error;\nextern void PO_TableReset(void);')
        replay = replay.replace('memset(&c,0,sizeof(c));c.rng=0x5D;',
            'po_opponent=atoi(argv[1]);PO_TableReset();\n memset(&c,0,sizeof(c));c.rng=0x5D;')
        replay = replay.replace('PO_Frame(&c,&f);', 'PO_Frame(&c,&f);assert(!po_error);')
    (out/'replay.c').write_text(replay)
    shim = out/'video_host.c'
    shim.write_text('''#include <assert.h>
#include <string.h>
#include "PunchOutNativeVideo.h"
#include "PunchOutNativeTiles.h"
#include "PunchOutNativeTileStorage.h"
unsigned char video_entry[2048],video_ppu[2048],video_working[256],video_present[260];
static u8 video_error;
extern u8 PO_MacMotionRead(void*,u8,u16);
u8 *PO_NativeVideo_Working(void){return video_working;}
u8 PO_NativeVideo_Handoff(u8 match,u8 *r,u16 size){
 (void)match;assert(size==2048);
 const u8 registers[]={0x10,0x13,0x14,0x15,0x16,0x17,0x20,0x21,
  0x63,0x64,0x66,0x67,0x69,0x80,0x81,0x82,0xb0,0xb1,0xb2,0xb3};
 for(unsigned i=0;i<sizeof(registers);++i)r[registers[i]]=video_entry[registers[i]];
 for(unsigned a=0xa0;a<0xac;++a)r[a]=video_entry[a];
 memcpy(video_working,video_entry+512,256);video_error=0;return 0;
}
u8 PO_NativeTiles_Read(u16 a){return PO_MacMotionRead(0,11,a);}
void PO_NativeTiles_Write(u16 a,u8 v){
 if(a<0x2000 || a>=0x2800 || PO_NativeTiles_ShadowIndex(a)==255){video_error=99;return;}
 video_ppu[a-0x2000]=v;
}
u8 PO_NativeVideo_Present(const u8 *r,u16 size){
 assert(size==2048);memcpy(video_present,video_working,256);
 video_present[256]=r[0xa9]&31;video_present[257]=r[0x69]&31;
 video_present[258]=(r[0x10]&32)?16:8;video_present[259]=r[0x15];
 return video_error;
}
''')
    files = [p for p in (ROOT/'src').glob('PunchOut*.c') if not any(x in p.name for x in
        ('Native', 'MacSequence', 'Input', 'RenderStub', 'Progress', 'Core.c'))]
    files.extend(ROOT/'src'/('PunchOut'+name+'.c') for name in
        ('MacSequence', 'Input', 'NativeContact', 'NativeRewards', 'NativeFight',
         'NativeOpponent', 'NativeCrowd', 'NativeOAM', 'NativeTiles'))
    if seed_layouts:
        code = shim.read_text()
        begin = code.index('u8 PO_NativeVideo_Handoff(')
        end = code.index('u8 PO_NativeTiles_Read(', begin)
        code = code[:begin]+code[end:]
        code += '''
unsigned char video_image[131072];volatile u8 po_error;
u8 PO_NativeRowStorage_Epoch(void){return 0;}
u8 PO_NativeRowStorage_ReadPhysical(u32 a,u8 *to,u8 n){
 if(!n || a>=131072UL || a+n>131072UL || (u32)(u16)a+n>65536UL)return 0;
 memcpy(to,video_image+a,n);return 1;
}
'''
        shim.write_text(code)
        files += [ROOT/'src/PunchOutNativeVideoSeed.c', ROOT/'src/PlayableNativeVideoSeed.c']
    if resident_reads:
        code = shim.read_text().replace('u8 PO_NativeTiles_Read(u16 a){return PO_MacMotionRead(0,11,a);}', '''
extern u8 PO_TableByte(const void *);
u8 PO_NativeTiles_Read(u16 a){
 assert(a>=PO_NATIVE_TILE_SOURCE && a-PO_NATIVE_TILE_SOURCE<PO_NATIVE_TILE_BYTES);
 return PO_TableByte((const void *)(uintptr_t)(PO_NATIVE_TILE_VIRTUAL+a-PO_NATIVE_TILE_SOURCE));
}''')
        code += '''
volatile u8 po_opponent,po_epoch;
void scene_read(u32 a,void *to,u16 n){
 assert(n && a<131072UL && a+n<=131072UL && (u32)(u16)a+n<=65536UL);
 memcpy(to,video_image+a,n);
}
'''
        shim.write_text(code)
        files += [ROOT/'src/PlayableStorage.c']
        flags += ['-DPO_MAC_SEQUENCE_SPI=1', '-DPO_SHARED_SCENE_READ=1']
        # The physical provider is host memory, but address translation and
        # cache behavior are the production PlayableStorage implementation.
    flags += ['-DPO_NATIVE_VIDEO=1']
    exe = out/'video.exe'
    subprocess.run([host_compiler(), '-std=c99', '-O2', '-DPO_DIAGNOSTICS=0',
        '-DPO_ATLAS_RENDERER=1', '-DPO_COMPLETE_ROSTER=1', '-DSTATE_FUZZ_INVINCIBLE=0',
        *flags, '-I'+str(out), '-I'+str(ROOT/'src'), '-I'+str(ROOT/'kernel'), *map(str, files),
        str(out/'replay.c'), str(shim), '-o', str(exe)], check=True)
    return exe, [*files, out/'replay.c', out/'Core.c', shim, out/'uzebox.h', out/'avr/pgmspace.h']


def shadow_addresses():
    # Independent expansion of the original mutable nametable regions.
    addresses = {0x2163+row*32+col for row in range(19) for col in range(5)}
    addresses |= {0x2228+row*32+col for row in range(6) for col in range(17)}
    addresses |= {0x2361, 0x2362, 0x2368, 0x23e3, 0x23e4, 0x23e5}
    addresses |= set(range(0x2718, 0x2720))
    assert len(addresses) == 211
    return sorted(addresses)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--matches', nargs='+', type=int, default=list(range(14)))
    p.add_argument('--frames', type=int, default=512)
    p.add_argument('--profiles', nargs='+', default=['defense', 'pressure'])
    p.add_argument('--seed', type=lambda v: int(v, 0), default=0x4695010)
    p.add_argument('--scenario', choices=('fresh', 'exhausted', 'one-health'), default='fresh')
    p.add_argument('--seed-layouts', type=Path,
        help='Use the real match-tagged seed reader/adapter with allocated NV51 images')
    p.add_argument('--resident-reads', action='store_true',
        help='Use production PlayableStorage and SPI Mac sequences; no full-ROM fallback')
    a = p.parse_args()
    if a.resident_reads and not a.seed_layouts:
        p.error('--resident-reads requires --seed-layouts')
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out/'validation.json').write_text('{"passed":false,"status":"incomplete"}\n')
    bindings = {}

    def bind(path):
        raw = path.read_bytes()
        bindings[str(path.resolve())] = hashlib.sha256(raw).hexdigest()
        return raw

    # Bind before building; any source change during the run invalidates it.
    for path in [Path(__file__), *sorted((ROOT/'src').glob('PunchOut*')),
                 ROOT/'tools/fuzz_fight_states.py', ROOT/'tools/fuzz_mac_motion.py',
                 ROOT/'tools/capture_native_mac_contexts.py', ROOT/'tools/nes_fight_reference.py',
                 ROOT/'tools/mini6502.py', ROOT/'tools/capture_bout_intros.py',
                 ROOT/'tools/screen_capture.py', ROOT/'tools/extract_presentation_backgrounds.py',
                 ROOT/'src/PlayableStorage.c', ROOT/'src/PlayableStorage.h',
                 ROOT/'src/PlayableNativeVideoSeed.c',
                 ROOT/'assets/punchout.nes']:
        if path.is_file():
            bind(path)
    if a.seed_layouts:
        seed_manifest = json.loads(bind(a.seed_layouts/'validation.json'))
        assert seed_manifest['passed'] and seed_manifest['extension'] == 'NV51'
        for path, digest in seed_manifest['source_bindings'].items():
            assert hashlib.sha256(bind(Path(path))).hexdigest() == digest, path
    exe, compiled = build(out, a.seed_layouts, a.resident_reads)
    for path in [exe, *compiled]:
        bind(path)
    configure_fields(True, ['-DPO_ROM_OPP_PATTERN=1'])
    primary = dict(fuzz.PRIMARY)
    primary.update(graphics_geometry=(0x80, 0x81, 0x82),
        graphics_state=(0xa0, 0xa1, 0xa2, 0xa3, 0xa4, 0xa5, 0xa6, 0xa7, 0xa8, 0xa9, 0xaa,
                        0xb0, 0xb1, 0xb2, 0xb3),
        tile_queue=(0x63, 0x64, 0x66, 0x67, 0x69), native_error=(0xcf,))
    addresses = shadow_addresses()
    stride = 2048+256+260+211
    cases = []
    passed = True
    for match in a.matches:
        for profile_index, profile in enumerate(a.profiles):
            memory, cpu = live_entry(match)
            n = NesFight(match)
            n.m, n.cpu = memory, cpu
            memory.cpu = cpu
            entry = fuzz.entry_for(match, a.scenario)
            # Controlled scenario setup occurs once, before either replay.
            # Preserve the entrance's PPU and DMA state; only RAM differs.
            memory[:2048] = entry
            seed = a.seed+match*32+profile_index
            buttons = fuzz.inputs(profile, seed, a.frames)
            tag = f'm{match:02}-{profile}'
            entry_file = out/(tag+'.entry')
            entry_file.write_bytes(entry)
            ppu_file = out/(tag+'.ppu')
            ppu_file.write_bytes(memory.ppu[0x2000:0x2800])
            (out/(tag+'.inputs')).write_bytes(buttons)
            command = [str(exe), str(match), str(entry_file), str(ppu_file)]
            if a.seed_layouts:
                seed_file = a.seed_layouts/f'fight-{match:02}.bin'
                layout = json.loads(bind(a.seed_layouts/f'fight-{match:02}.json'))
                assert hashlib.sha256(bind(seed_file)).hexdigest() == layout['sha256']
                command.append(str(seed_file.resolve()))
            actual = subprocess.check_output(command, input=buttons)
            assert len(actual) == len(buttons)*stride, (len(actual), len(buttons)*stride)
            first = None
            compared = 0
            for tick, button in enumerate(buttons):
                prior_scroll = memory[0x15]
                want = n.frame(button)
                at = tick*stride
                got = actual[at:at+2048]
                diffs = {name: dict(ROM=fuzz.value(name, want, aa), native=fuzz.value(name, got, aa))
                    for name, aa in primary.items() if fuzz.value(name, want, aa) != fuzz.value(name, got, aa)}
                display = bytes(memory.visible_oam)+bytes((memory.banks[1], memory.banks[3],
                    16 if memory[0x2000]&32 else 8, prior_scroll))
                checks = dict(working_OAM=(want[512:768], actual[at+2048:at+2304]),
                    display_OAM_and_metadata=(display, actual[at+2304:at+2564]),
                    Mac_PPU_shadow=(bytes(memory.ppu[addr] for addr in addresses),
                                    actual[at+2564:at+stride]))
                for name, (expected, observed) in checks.items():
                    if expected != observed:
                        diffs[name] = [(i, x, y) for i, (x, y) in enumerate(zip(expected, observed)) if x != y][:16]
                if diffs:
                    first = dict(update=tick+1, fields=diffs)
                    (out/(tag+'.first-native.bin')).write_bytes(actual[at:at+stride])
                    (out/(tag+'.first-ROM.ram')).write_bytes(want)
                    passed = False
                    break
                compared += 1
                if want[0] in (0x40, 0xfd, 0xfe):
                    break
            case = dict(match=match, profile=profile, scenario=a.scenario, seed=seed,
                requested_updates=len(buttons), matching_updates=compared, first_difference=first)
            cases.append(case)
            print('PASS' if first is None else 'FAIL', case, flush=True)
            for path in (entry_file, ppu_file, out/(tag+'.inputs')):
                bind(path)
    for path, digest in bindings.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest, path
    report = dict(passed=passed, host_core_integration=True, original_ROM_executed=True,
        frontend_is_host_test_only=True, AVR_full_target_verified=False,
        resident_data_allocated=False, ship_eligible=False,
        real_seed_reader_integrated=a.seed_layouts is not None,
        resident_ROM_reads=a.resident_reads, production_sparse_ROM_reader=a.resident_reads,
        full_ROM_read_fallback=not a.resident_reads,
        seed_reader_backend='host physical-image copy' if a.seed_layouts else 'direct entry-RAM seed',
        invincible=False, mid_bout_resynchronization=False,
        full_entrance_PPU_and_OAM=True, working_and_display_OAM_compared=True,
        Mac_shadow_bytes_per_update=211, fields_compared=primary,
        matching_updates=sum(c['matching_updates'] for c in cases),
        cases=cases, source_bindings=bindings)
    (out/'validation.json').write_text(json.dumps(report, indent=2)+'\n')
    raise SystemExit(0 if passed else 1)


if __name__ == '__main__':
    main()
