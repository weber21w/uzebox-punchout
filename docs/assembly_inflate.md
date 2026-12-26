# Local LZ copy assembly

The resident decoder's short-distance path now uses an inline AVR copy loop
in `src/resident_inflate.inc`. It advances source and destination pointers
instead of rebuilding the indexed source address and incrementing a 16-bit
output index for every byte. The C implementation remains for host builds.

The source wraps within the first 256 bytes of `po_lines`, which is not
page-aligned. When its low byte returns to the buffer's starting low byte,
the loop subtracts one from the pointer's high byte. The destination remains
linear. Copies proceed forward so newly written bytes remain available for
overlapping LZ runs. A zero byte counter represents a 256-byte copy; callers
always supply a nonempty span that ends within the current output block.

The inline assembly declares the modified 256-byte memory region, early-clobber
pointers, byte counter and temporary. It does not mask interrupts or change
SPI transfers, token parsing, long-distance copies or history-bank mapping.

`tools/test_inflate_assembly.py` executes the actual linked instruction block.
It checks all 65,536 start/distance pairs with copies ending at the block edge,
plus every copy length at four critical distances. The 66,560 cases copy
8,552,960 bytes and cover 33,410 source wraps, 33,150 overlapping runs and 260
full-block copies. Memory guards, pointer results, zero register and all
unmodified registers are checked. The test is included in future playable
builds. Passing an earlier ELF also compares its compiled C loop:

```
python tools/test_inflate_assembly.py [prior-Playable.elf]
```

The assembly loop costs ten clocks per copied byte, with one clock saved on
the final branch. Sampled loops total 180,739 clocks versus 307,355 for the old
C loop, about 41% fewer. This excludes pointer setup, token parsing, SPI and
SD work; it is not a whole-loader speedup measurement.

Live emulator checks cover Glass Joe and Sandman on 128 KB SPI RAM. Both
entrances match original pixels and audio, expand the complete fight/common
data correctly, restore the palettes, and retain the correct static ring and
HUD glyph data after 60 further fields. All 232 scanlines retain 1,820-clock
timing. The measured stack gaps are 142 and 140 bytes respectively. Hardware
has not been tested.

The cartridge uses 60,636 flash bytes, leaving 804 free. This saves two bytes;
the principal benefit is fewer copy-loop cycles. Static SRAM remains 3,778
bytes, with 318 before stack. Packaged SD resources are unchanged. Final
hashes and test evidence are recorded in
`default/playable/inflate-assembly-release-validation.json`.
