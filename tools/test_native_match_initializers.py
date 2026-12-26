#!/usr/bin/env python3
"""Replay native first-round packets through the cartridge's actual loader.

This is a host component test. It uses crowd_start_match verbatim and expands
the AVR's two-byte null pointer for the host ABI only after loading. No gameplay
RAM, clock, RNG or controller phase is repaired after the initializer is loaded.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import host_compiler
from test_native_mac_display import RETAINED

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--initializers', type=Path, required=True)
    p.add_argument('--campaign', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--triplet-loader', action='store_true', help='Exercise the current two-bank TripletCrowd loader')
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    init = a.initializers.resolve()
    manifest = json.loads((init / 'validation.json').read_text())
    campaign = json.loads((a.campaign / 'validation.json').read_text())
    assert manifest['passed'] and campaign['passed']
    build = manifest['packed_build']
    packed_source = (init / 'export.c').read_text()
    assert hashlib.sha256(packed_source.encode()).hexdigest() == manifest['source_sha256']
    packed = Path(manifest['packed_folder'])
    assert (packed / 'build.json').exists()
    assert json.loads((packed / 'build.json').read_text()) == build
    code = (packed / 'replay.c').read_text()
    code = code.replace('#include "Core.c"', '#include <stddef.h>\n#include <string.h>\n#include "Core.c"')
    loader_path=ROOT / ('src/TripletCrowd.inc' if a.triplet_loader else 'src/playable_crowd.inc')
    crowd = loader_path.read_text()
    begin = crowd.index('static void crowd_start_match(void){')
    loader = crowd[begin:crowd.index('\n}', begin) + 2]
    setup = r'''
static u8 native_packet[4096];
static struct {u16 base;} native_cw;
#define CW (&native_cw)
#define core c
static u16 word(const u8 *p){return p[0]|((u16)p[1]<<8);}
static void crowd_read(u8 bank,u16 address,void *to,u8 n){
 assert(bank==3 && address+n<=sizeof(native_packet));memcpy(to,native_packet+address,n);
}
'''
    helper = setup + loader + '\n#undef core\n#undef CW\n'
    if a.triplet_loader:
        helper='#include "TripletAssets.h"\n'+helper.replace(
            ' assert(bank==3 && address+n<=sizeof(native_packet));',
            ' assert(bank==0 && address>=PO_T3_CROWD_NATIVE);address-=PO_T3_CROWD_NATIVE;assert(address+n<=sizeof(native_packet));')
    # c is declared immediately after the included core.
    marker = 'static PunchOutCore c;static PunchOutRenderState f;'
    assert code.count(marker) == 1
    code = code.replace(marker, marker + '\n' + helper)
    begin = code.index(' memset(&c,0,sizeof(c));c.rng=0x5D;PO_StartMatch(')
    end = code.index('\n#ifdef _WIN32', begin)
    code = code[:begin] + r'''
 FILE *packet=fopen(argv[3],"rb");assert(packet);
 unsigned n=fread(native_packet+36,1,sizeof(native_packet)-36,packet);fclose(packet);assert(n>3);
 native_packet[32]=36;native_packet[33]=0;
 memset(&c,0xA5,sizeof(c));crowd_start_match();
 unsigned pointer=offsetof(PunchOutCore,bank0_framecmd_vm)+offsetof(PO_FrameCommandVM,stream);
 unsigned char *raw=(unsigned char*)&c;
 memmove(raw+pointer+sizeof(void*),raw+pointer+2,sizeof(c)-pointer-sizeof(void*));
 memset(raw+pointer,0,sizeof(void*));
''' + code[end:]
    # argv[3] is the initializer path in this driver, not a context-output flag.
    start = code.index('if(argc>3){u8 display[7]')
    end = code.index(';}', start) + 2
    code = code[:start] + code[end:]
    source = out / 'loaded.c'
    source.write_text(code)
    flags = ['-std=c99', '-O2', '-fpack-struct=1', '-fsigned-char',
        '-DPO_DIAGNOSTICS=0', '-DPO_ATLAS_RENDERER=1', '-DPO_COMPLETE_ROSTER=1',
        '-DPO_ROM_MAC_MOTION=1', '-DSTATE_FUZZ_INVINCIBLE=0',
        '-I' + str(packed), '-I' + str(ROOT/'src'), *build['extra_cflags']]
    exe = out / 'loaded.exe'
    subprocess.run([host_compiler(), *flags, *map(str, sorted(packed.glob('PunchOut*.c'))),
                    str(source), '-o', str(exe)], check=True)
    cases = []
    for case in campaign['cases']:
        assert not case['invincible'] and case['scenario'] == 'fresh'
        entry = (a.campaign / case['entry_file']).resolve()
        assert hashlib.sha256(entry.read_bytes()).hexdigest() == case['entry_sha256']
        assert manifest['cases'][case['match']]['entry_sha256'] == case['entry_sha256']
        buttons = (a.campaign / case['input_file']).read_bytes()
        assert hashlib.sha256(buttons).hexdigest() == case['input_sha256']
        buttons = buttons[:case['compared_updates']]
        packet = init / f'init-{case["match"]:02}.bin'
        assert hashlib.sha256(packet.read_bytes()).hexdigest() == manifest['cases'][case['match']]['sha256']
        expected = subprocess.check_output([str((a.campaign / 'mortal.exe').resolve()),
                                            str(case['match']), str(entry)], input=buttons)
        actual = subprocess.check_output([str(exe), str(case['match']), str(entry), str(packet)], input=buttons)
        assert len(actual) == len(expected) == len(buttons) * 2048
        diff = None
        for tick in range(len(buttons)):
            mismatch = [v for v in RETAINED if expected[tick*2048+v] != actual[tick*2048+v]]
            if mismatch:
                diff = dict(update=tick+1, addresses=[f'{v:03x}' for v in mismatch])
                break
        cases.append(dict(case=case['case'], updates=len(buttons), first_difference=diff))
        print(case['case'], diff, flush=True)
    report = dict(passed=all(c['first_difference'] is None for c in cases),
        component_only=True, avr_execution_verified=False, runtime_integrated=False,
        actual_loader_used=True, post_load_gameplay_repairs=False,
        cases=cases, matching_updates=sum(c['updates'] for c in cases if c['first_difference'] is None),
        loader_sha256=hashlib.sha256(loader.encode()).hexdigest(),
        loader_path=str(loader_path),
        initializers_sha256=hashlib.sha256((init/'validation.json').read_bytes()).hexdigest(),
        reference_campaign_sha256=hashlib.sha256((a.campaign/'validation.json').read_bytes()).hexdigest(),
        tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest())
    (out / 'validation.json').write_text(json.dumps(report, indent=2) + '\n')
    assert report['passed'], 'Serialized native entry diverged'
    print('PASS', len(cases), 'cases;', report['matching_updates'], 'matching loaded-entry updates')


if __name__ == '__main__':
    main()
