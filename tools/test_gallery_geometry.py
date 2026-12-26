"""Regression: live sprite-size changes must retain the profile's tile stride."""
from pathlib import Path
from extract_chr_graphics import read_ines
from extract_live_fight_graphics_states import make_memory, read_headers
from mini6502 import CPU

root = Path(__file__).resolve().parents[1]
rom = read_ines(root / 'assets/punchout.nes')
checks = 0
for header in read_headers(rom.prg):
    memory = make_memory(rom.prg, header)
    stride = bytes(memory[0x81:0x83])
    # Both original mode-change handlers tail-call $C550. Stop at that boundary
    # so this test isolates the geometry update from the next animation command.
    memory[0xc550] = 0x60
    memory[0x10] = 0xb5
    CPU(memory).call(0xc6ca)
    assert memory[0x80] == 8 and memory[0x10] == 0x95
    assert bytes(memory[0x81:0x83]) == stride
    CPU(memory).call(0xc6d7)
    assert memory[0x80] == 16 and memory[0x10] == 0xb5
    assert bytes(memory[0x81:0x83]) == stride
    checks += 1
print(f'{checks} profiles: both sprite-size transitions preserve tile stride and blank tile')
