#!/usr/bin/env python3
"""Recover normal fight setup nametables by executing the ROM's PPU commands.

The first asset builder uses the six 8x8-sprite opponent profiles. Their top and
bottom horizontal scroll agree ($B0), so no raster split timing is guessed.
Dynamic HUD patches and 8x16-mode split timing are outside this setup extractor.
"""
from dataclasses import dataclass

from extract_presentation_backgrounds import make_memory, expect
from mini6502 import CPU


@dataclass
class FightBackground:
    nametables: bytes
    writes: list
    scroll_x: int
    nametable: int
    scroll_y: int
    control: int

    def fetch(self, y, index):
        """Return tile, fine Y, attribute palette for 34 logical tile fetches."""
        if not (0 <= y < 224 and 0 <= index < 34):
            raise ValueError((y, index))
        column = self.nametable * 32 + self.scroll_x // 8 + index
        nt, column = (column // 32) & 1, column % 32
        row = (self.scroll_y + y) // 8
        offset = nt * 1024 + row * 32 + column
        attribute = self.nametables[nt * 1024 + 960 + (row // 4) * 8 + column // 4]
        shift = ((row & 2) << 1) | (column & 2)
        return self.nametables[offset], (self.scroll_y + y) & 7, (attribute >> shift) & 3


def extract(prg):
    expect(prg, 0xAB76, 13, 0xA000,
           bytes.fromhex("A9 01 20 18 C1 A9 02 20 18 C1"), "fight background calls")
    expect(prg, 0xABA0, 13, 0xA000,
           bytes.fromhex("A0 01 A9 B0 84 14 84 16 85 15 38 ED CC 05 85 13"),
           "fight scroll setup")
    expect(prg, 0xA1D8, 13, 0xA000, bytes.fromhex("A9 10 8D 00 20"), "background table")
    memory = make_memory(prg)
    # $BF3C -> $AA64 maps bank 12 before selectors 1 and 2.
    memory[0x8000:0xA000] = prg[12 * 8192:13 * 8192]
    memory[0x10] = 0x10
    cpu = CPU(memory)
    cpu.call(0xAA0A)  # vertical mirroring and zero vertical scroll
    for selector in (1, 2):
        memory.current_selector = selector
        cpu.a = selector
        cpu.call(0xC118, maxsteps=250000)
    written = {address for _, address, _ in memory.writes}
    if written != set(range(0x2000, 0x2800)):
        raise ValueError("fight setup did not define both full nametables")
    # Execute the original scroll setup for the 8x8 profiles ($05CC=0).
    cpu.pc = 0xABA0
    for _ in range(20):
        if cpu.pc == 0xABB0:
            break
        cpu.step()
    else:
        raise ValueError("fight scroll setup did not terminate")
    assert memory[0x12] == 0 and memory[0x13] == memory[0x15] == 0xB0
    assert memory[0x14] == memory[0x16] == 1 and memory[0x20] == 0
    return FightBackground(bytes(memory.ppu[0x2000:0x2800]), memory.writes,
                           memory[0x13], memory[0x14], memory[0x20], memory[0x10])
