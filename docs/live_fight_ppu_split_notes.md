# Live-fight PPU split notes (v106)

This note records only facts needed by the custom Uzebox video-mode work.

The public reverse-engineering source at
`nmikstas/mike-tysons-punch-out-disassembly` shows the fixed-bank `$A09A`
routine checking that both sprites and background are enabled, waiting for the
NES sprite-0 hit, then applying a horizontal split:

- X scroll comes from RAM `$15`;
- Y scroll is written as zero;
- PPUCTRL low nametable bits are replaced by RAM `$16`;
- the background pattern table is normally `$1000` (`PPUCTRL` bit 4 set).

The active-fight startup path reaches `$AB58` before the game engine is enabled.
The existing local ROM analysis already establishes that nearby fight setup also
installs the three MMC2 latch sprites and the `05/05/00/1D` mapper quartet.

What is still intentionally unresolved here is the exact nametable image and the
fight-time values feeding `$15/$16`.  Those values must be extracted from the
user's exact Rev-A ROM/trace rather than inferred from screenshots.
