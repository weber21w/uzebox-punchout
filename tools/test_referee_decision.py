"""Compare the port's round-three result with the original $AAC1 routine."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from avr_tools import host_compiler
from nes_fight_reference import NesFight
from test_live_fight_graphics_bridge import write_stubs

ROOT = Path(__file__).resolve().parents[1]
RUNNER = r'''
#include <stdio.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#include "PunchOutRefereeVM.h"

int main(void)
{
#ifdef _WIN32
    _setmode(_fileno(stdin), _O_BINARY);
    _setmode(_fileno(stdout), _O_BINARY);
#endif
    unsigned char input[12];
    while (fread(input, sizeof(input), 1, stdin) == 1)
    {
        unsigned char ram[2048] = {0};
        PO_RefereeVM referee = {0};
        for (unsigned i = 0; i < 6; ++i)
            ram[0x3E8 + i - RAM_PAGE_OFFSET] = input[i];
        for (unsigned i = 0; i < 4; ++i)
            ram[0x5C8 + i - PROFILE_PAGE_OFFSET] = input[6 + i];
        ram[0x3D0 - RAM_PAGE_OFFSET] = input[10];
        ram[0x3D1 - RAM_PAGE_OFFSET] = input[11];
        putchar(PO_RefereeVM_DecideFightAfterRound3(&referee, ram, sizeof(ram)));
    }
    return ferror(stdin) || ferror(stdout);
}
'''

cases = []
expected = bytearray()
for match in range(14):
    game = NesFight(match)
    threshold = bytes(game.m[0x5C8:0x5CC])
    points = int(''.join(map(str, threshold))) * 100
    for score in sorted({0, 999999, points - 100, points - 1, points, points + 99}):
        digits = bytes(map(int, f'{score:06d}'))
        game.m[0x3E8:0x3EE] = digits
        for knockdowns in (b'\x00\x00', b'\x08\x00', b'\x00\x08'):
            game.m[0x3D0:0x3D2] = knockdowns
            game.cpu.call(0xAAC1)
            verdict = game.m[0xC1]
            assert verdict in (0xAA, 0xAB), verdict
            expected.append(5 if verdict == 0xAA else 6)
            cases.append(digits + threshold + knockdowns)

with TemporaryDirectory() as temp:
    work = Path(temp)
    write_stubs(work)
    source = work / 'decision.c'
    source.write_text(RUNNER)
    program = work / 'decision.exe'
    for packed in (False, True):
        flags = ['-DRAM_PAGE_OFFSET=0', '-DPROFILE_PAGE_OFFSET=0']
        if packed:
            flags = ['-DRAM_PAGE_OFFSET=0x200', '-DPROFILE_PAGE_OFFSET=0x2D0',
                     '-include', str(ROOT / 'src/PlayableStorage.h')]
        subprocess.run([host_compiler(), '-std=c99', '-O2', '-DPO_DIAGNOSTICS=0',
                        '-ffunction-sections', '-Wl,--gc-sections', '-I', str(work),
                        '-I', str(ROOT / 'src'), *flags, str(source),
                        str(ROOT / 'src/PunchOutRefereeVM.c'), '-o', str(program)], check=True)
        actual = subprocess.check_output([str(program)], input=b''.join(cases))
        assert len(actual) == len(expected)
        for index, (received, wanted) in enumerate(zip(actual, expected)):
            assert received == wanted, (packed, index, cases[index], received, wanted)

print(f'Passed {2 * len(cases)} original-ROM decision cases across both RAM layouts')
