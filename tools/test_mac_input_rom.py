#!/usr/bin/env python3
"""Differentially test the translated input routines against the supplied ROM.

Executes actual 6502 instructions, not a second Python translation. Does not
claim whole-fight parity or validate the provisional MacActionVM timers.
"""
import argparse
from pathlib import Path
import random
import subprocess
import tempfile
import sys

ROOT = Path(__file__).resolve().parents[1]
SIZE = 0x349


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--project-root', type=Path, default=ROOT)
    parser.add_argument('--source-dir', type=Path)
    parser.add_argument('--cc', default='gcc')
    args = parser.parse_args()
    root = args.project_root.resolve()
    src = args.source_dir or root / 'src'
    sys.path.insert(0, str(root / 'tools'))
    from mini6502 import CPU
    from test_live_fight_graphics_bridge import write_stubs

    rom = (root / 'assets/punchout.nes').read_bytes()
    assert rom[:4] == b'NES\x1a' and rom[4] == 8 and not rom[6] & 4
    prg = rom[16:16 + 131072]
    base = bytearray(65536)
    base[0x8000:0xA000] = prg[11 * 8192:12 * 8192]
    base[0xA000:] = prg[13 * 8192:]
    assert base[0x8121:0x8125] == bytes.fromhex('a550f061')
    assert base[0xAFC4:0xAFC8] == bytes.fromhex('a5d0290f')
    rng = random.Random(0x8121)
    vectors, expected = bytearray(), []

    def add(mode, buttons, state, label):
        vectors.extend(bytes((mode, buttons)) + state)
        m = bytearray(base)
        m[:SIZE] = state
        if mode == 0:
            m[0xD0] = buttons
            CPU(m).call(0xAFC4)
        else:
            CPU(m).call(0x8121)
        expected.append((bytes(m[:SIZE]), label))
        return bytearray(m[:SIZE])

    # Every button combination, with release, hold, change-without-release,
    # and re-press sequences, both while blocking and in the waiting state.
    for status in (1, 7, 0x87):
        for buttons in range(256):
            state = bytearray(SIZE)
            state[0x50] = status
            for step, value in enumerate((0, buttons, buttons, buttons ^ 15,
                                           buttons ^ 15, 0, 0, buttons, buttons)):
                state = add(0, value, state, f'poll/{status}/{buttons}/{step}')

    # Pending combinations exercise consumption priority independently of
    # freshly pressed buttons, including lack of stars/can-punch and locks.
    for status in (0, 1, 2, 7, 0x3F, 0x40, 0x81):
        for pending in range(16):
            for direction in range(16):
                for can_punch in (0, 1):
                    state = bytearray(SIZE)
                    state[0x50] = status
                    state[0xBC] = can_punch
                    state[0xD0] = state[0xD2] = direction
                    state[0x342] = (pending + direction) % 4
                    state[0x348] = direction
                    state[0x6B] = direction & 1
                    for i, address in enumerate((0xD3, 0xD5, 0xD7, 0xD9)):
                        state[address] = 0x81 if pending & (1 << i) else 1
                    add(1, 0, state, f'select/{status}/{pending}/{direction}/{can_punch}')

    for i in range(4096):
        state = bytearray(rng.randbytes(SIZE))
        state[0x50] = rng.choice((1, 2, 7, 0x40, 0x81))
        state[0x51] = rng.choice((0, 1, 0x80))
        state[0xBC] = rng.choice((0, 1))
        state[0x342] = rng.choice((0, 1, 3))
        add(i & 1, rng.randrange(256), state, f'random/{i}')

    # A sustained controller sequence feeding both routines, with action
    # completion emulated only by clearing the status/busy gate each tick.
    state = bytearray(SIZE)
    state[0xBC] = state[0x342] = 1
    for tick in range(1024):
        state[0x50] = 1
        state[0x51] = 0
        if tick % 4 == 0:
            buttons = rng.randrange(256)
        state = add(0, buttons, state, f'sequence/poll/{tick}')
        state = add(1, 0, state, f'sequence/select/{tick}')

    harness = '''#include <stdio.h>
#include "PunchOutInput.h"
int main(int argc, char **argv) {
    unsigned char row[0x34B]; FILE *in, *out;
    if(argc != 3) return 2;
    in = fopen(argv[1], "rb"); out = fopen(argv[2], "wb");
    if(!in || !out) return 3;
    while(fread(row, 1, sizeof(row), in) == sizeof(row)) {
        if(row[0] == 0) PO_Input_Poll(row+2, 0x349, row[1]);
        else PO_Input_SelectFight(row+2, 0x349);
        if(fwrite(row+2, 1, 0x349, out) != 0x349) return 4;
    }
    if(ferror(in)) return 5;
    fclose(in); return fclose(out) != 0;
}
'''
    with tempfile.TemporaryDirectory(prefix='po-input-') as name:
        tmp = Path(name)
        write_stubs(tmp / 'include')
        (tmp / 'test.c').write_text(harness)
        (tmp / 'in.bin').write_bytes(vectors)
        exe = tmp / 'input-test.exe'
        subprocess.run([args.cc, '-std=c99', '-Wall', '-Wextra', '-Werror',
                        '-I', str(tmp / 'include'), '-I', str(src),
                        str(src / 'PunchOutInput.c'), str(tmp / 'test.c'),
                        '-o', str(exe)], check=True)
        subprocess.run([str(exe), str(tmp / 'in.bin'), str(tmp / 'out.bin')], check=True)
        actual = (tmp / 'out.bin').read_bytes()
    assert len(actual) == len(expected) * SIZE
    for i, (want, label) in enumerate(expected):
        got = actual[i * SIZE:(i + 1) * SIZE]
        # The C translation does not emulate the 6502 hardware stack.
        for address in (*range(0x100), *range(0x200, SIZE)):
            if got[address] != want[address]:
                raise AssertionError(f'{label}: ${address:04X}: C={got[address]:02X}, ROM={want[address]:02X}')
    print(f'PASS {len(expected)} ROM differential cases ($AFC4 input history, $8121 fight selection)')
    print('Scope: stable controller samples and human fight input; action streams and attract mode excluded.')


if __name__ == '__main__':
    main()
