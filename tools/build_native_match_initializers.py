#!/usr/bin/env python3
"""Export native first-round initialization with the original entrance phase.

The current cartridge's serialized legacy initializers cannot initialize the
native mechanics. These isolated fixtures use the current native core, packed
RAM and sparse ROM reader. They include the same once-only entrance alignment
as the differential harness, and must still be allocated into campaign assets.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from avr_tools import host_compiler, tool
from fuzz_fight_states import entry_for

ROOT = Path(__file__).resolve().parents[1]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--packed', type=Path, default=ROOT / 'build/native-mac-sparse-packed-v25b')
    p.add_argument('--avr', type=Path, default=ROOT / 'build/native-mac-avr-v16-v29c/Playable.elf')
    a = p.parse_args()
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    packed = a.packed.resolve()
    report = json.loads((packed / 'build.json').read_text())
    assert report['packed_bytes'] == 816 and report['sparse_native_data']
    packed_digest = digest(b''.join(v.read_bytes() for v in sorted(packed.glob('*'))
                                    if v.suffix in ('.c', '.h', '.inc')))
    assert packed_digest == report['sources_sha256'], 'Packed sources changed'
    flags = ['-std=c99', '-O2', '-fpack-struct=1', '-fsigned-char',
             '-DPO_DIAGNOSTICS=0', '-DPO_ATLAS_RENDERER=1', '-DPO_COMPLETE_ROSTER=1',
             '-DPO_ROM_MAC_MOTION=1', '-DSTATE_FUZZ_INVINCIBLE=0',
             '-I' + str(packed), *report['extra_cflags']]
    code = (packed / 'replay.c').read_text().replace('#include "Core.c"',
        '#include <stddef.h>\n#include <string.h>\n#include "Core.c"')
    start = code.index(' int b;while((b=getchar())!=EOF)')
    code = code[:start] + r'''
 unsigned pointer=offsetof(PunchOutCore,bank0_framecmd_vm)+offsetof(PO_FrameCommandVM,stream);
 assert(c.bank0_framecmd_vm.stream==0);
 unsigned char *raw=(unsigned char*)&c;
 if(argc>3){
  printf("{\"host_size\":%u,\"avr_size\":%u,\"pointer_offset\":%u,\"host_pointer_size\":%u}\n",
   (unsigned)sizeof(c),(unsigned)(sizeof(c)-sizeof(void*)+2),pointer,(unsigned)sizeof(void*));
  return 0;
 }
 fwrite(raw,1,pointer,stdout);putchar(0);putchar(0);
 fwrite(raw+pointer+sizeof(void*),1,sizeof(c)-pointer-sizeof(void*),stdout);
 return 0;
}
'''
    source = out / 'export.c'
    source.write_text(code)
    units = [v for v in sorted(packed.glob('PunchOut*.c'))]
    exe = out / 'export.exe'
    subprocess.run([host_compiler(), *flags, *map(str, units), str(source), '-o', str(exe)], check=True)
    nm = subprocess.check_output([tool('avr-nm'), '-S', str(a.avr)], text=True)
    core_size = int(next(line.split()[1] for line in nm.splitlines() if line.split()[-1] == 'core'), 16)
    cases = []
    for match in range(14):
        entry = entry_for(match, 'fresh')
        entry_file = out / f'm{match:02}.entry'
        entry_file.write_bytes(entry)
        command = [str(exe), str(match), str(entry_file)]
        layout = json.loads(subprocess.check_output([*command, 'layout'], text=True))
        assert layout['avr_size'] == core_size, (layout, core_size)
        initialized = subprocess.check_output(command)
        assert len(initialized) == core_size
        # The native queue alias is the only retained RAM relocation.
        addresses = (*range(0x100), *range(0x300, 0x400), *range(0x4D0, 0x600))
        expected = bytearray(entry[address] for address in addresses)
        expected[0x62] = entry[0x410]
        # Initializers also contain script VM scratch and compatibility state;
        # only fields actually verified at entry are asserted here. Full-frame
        # differential tests remain the authority for their first use.
        for address in (0, 1, 2, 5, 6, 0x15, 0x19, 0x1E, 0x42, 0x43,
                        0x50, 0x60, 0x61, 0x70, 0x71,
                        0x300, 0x301, 0x302, 0x304, 0x305, 0x306, 0x307,
                        0x308, 0x309, 0x30A, 0x323, 0x324, 0x348, 0x391, 0x398):
            index = address if address < 256 else address - 512
            # The poll counter is a named core field until the first update.
            if address == 0x1E:
                continue
            assert initialized[index] == expected[index], (match, hex(address), initialized[index], expected[index])
        # Same sparse write packet consumed by crowd_start_match(): each run
        # has a 16-bit core offset, one-byte count and literal bytes.
        packet = bytearray()
        for offset in range(0, len(initialized), 255):
            run = initialized[offset:offset + 255]
            packet.extend(offset.to_bytes(2, 'little') + bytes((len(run),)) + run)
        packet.extend(b'\xff\xff\0')
        path = out / f'init-{match:02}.bin'
        path.write_bytes(packet)
        cases.append(dict(match=match, bytes=len(packet), core_bytes=len(initialized),
            sha256=digest(packet), entry_sha256=digest(entry), layout=layout,
            entrance_phase={f'{address:03x}':entry[address] for address in
                (0x1E, 0x19, 0x42, 0x43, 0x306, 0x307, 0x30A)}))
    result = dict(passed=True, component_only=True, runtime_integrated=False,
        native_first_round_only=True, first_update_fidelity_requires_differential_replay=True,
        core_bytes=core_size, cases=cases, packed_build=report, packed_folder=str(packed),
        source_sha256=digest(source.read_bytes()), tool_sha256=digest(Path(__file__).read_bytes()),
        avr_elf_sha256=digest(a.avr.read_bytes()))
    (out / 'validation.json').write_text(json.dumps(result, indent=2) + '\n')
    print('PASS', len(cases), 'native first-round initializers;', core_size, 'core bytes')


if __name__ == '__main__':
    main()
