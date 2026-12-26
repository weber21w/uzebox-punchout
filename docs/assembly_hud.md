# HUD packing assembly

`src/PlayableHud.s` replaces two foreground HUD operations used by numbers,
life bars and the pause menu. SPI transfers, retry-on-video-interrupt logic
and the six-clock pixel scanout remain in their existing routines.

`PO_RingGlyph` splices eight packed two-bit glyph pixels into the ring's
base-five triplet codes. It preserves the leading and trailing background
fragments for all three horizontal alignments. Bounded reciprocal multiplies
replace division by five and twenty-five. Partial triplets never exceed 24,
so their multiply by five also leaves the AVR zero register clear. The routine
uses caller-saved registers and neither masks interrupts nor accesses SPI.

`PO_RingLayout` returns both the triplet column and alignment for an unsigned
pixel X coordinate. It replaces the remainder division and repeated quotient
calculation with one reciprocal multiply. The caller derives the transfer
length directly from the alignment instead of performing signed division.

`tools/test_hud_assembly.py` executes the linked AVR routines. Its independent
reference unpacks base-five background digits, replaces exactly eight pixels,
and repacks through the inverse table. It covers every boundary-code pair,
every packed-byte value, three alignments, memory guards and callee-saved
registers. All 256 layout inputs are checked separately. The cycle comparison
uses the previous C algorithm with scalar glyph-byte locals to avoid needing
stack-frame emulation; it measures isolated packers, not complete HUD updates
or overall game speed.

The playable build also runs its existing mixer, pose, publication, referee
and native-fight regression checks. Live HUD validation checks the decoded
ring pixels and all 232 scanlines. Final sizes and artifact hashes are recorded
in `default/playable/hud-assembly-release-validation.json`.

```
python tools/build_playable.py --code-only
python tools/test_hud_assembly.py
python tools/test_spi_ring_live.py
```

The live test uses the private emulator API on port 19001. Hardware timing has
not been tested.

The published cartridge uses **60,638 flash bytes**, leaving **802 bytes free**.
That saves 44 bytes relative to the preceding build. Static SRAM remains
3,778 bytes, leaving 318 bytes before stack. The two new assembly routines use
144 and 22 bytes respectively; the surrounding C tile routine also shrinks.

All 41,136 glyph cases and 256 layout inputs pass. The packer takes 204 to 237
clocks per row; the 96 sampled C comparisons total 45,927 clocks versus 20,864
for assembly, about 55% fewer. Layout takes 15 clocks for every unsigned input.
Nine live HUD snapshots cover 172,800 exact pixels, and all 232 scanlines retain
1,820-clock timing without overruns. Packaged SD resources are byte-for-byte
identical to the preceding cartridge: no artwork, music, scripts or poses are
changed by this optimization.
