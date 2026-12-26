"""Compare $C890 replay with optional local FCEUX pre/post RAM captures.

Generate captures using trace_gallery_reference.lua; the ROM and captured RAM
are local diagnostic inputs, not required for the normal Uzebox build.
"""
from pathlib import Path
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import make_memory, read_headers, call_dispatch_routine

root = Path(__file__).resolve().parents[1]
rom = read_ines(root / 'assets/punchout.nes')
headers = {(h.body_bank, h.matchup): h for h in read_headers(rom.prg)}
count = 0
for before in sorted((root / 'build/nes-reference').glob('pre-*.bin')):
    after = before.with_name(before.name.replace('pre-', 'post-', 1))
    if not after.exists():
        continue
    source, expected = before.read_bytes(), after.read_bytes()
    memory = make_memory(rom.prg, headers[source[2], source[3]])
    memory[:2048] = source
    call_dispatch_routine(memory, 0xc890)
    assert memory[0x200:0x300] == expected[0x200:0x300], before.name
    assert memory[0x80:0x83] == expected[0x80:0x83], before.name
    assert memory[0xa9] == expected[0xa9], before.name
    count += 1
assert count, 'No reference captures found; run trace_gallery_reference.lua first'
print(f'{count} captured NES renders: OAM, geometry and CHR bank match exactly')
