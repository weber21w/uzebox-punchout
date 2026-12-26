# Crowd overlap and entry rendering investigation

The useful part of SFA2 is its dirty-span compositor, not its scanout format.
Its renderer restores changed background spans, blends every intersecting actor
in priority order, and presents a completed back buffer. That permits sprites
over any part of the background. Punch-Out currently draws opponents only on
scanlines 81..232; the upper 80 lines use a separate ring/HUD stream. Changing
the opponent's Y coordinate cannot draw through that split.

## What was reproduced

- Mac's second tired frame is NES background pose $04, a partial update after
  $02. Exporting $04 against a clean nametable loses torso and leg tiles.
  Export it after $02. The corrected pose occupies Y=158..214, instead of
  ending at 199, and matches the native tile writes. All 98 Mac/referee poses
  pass the pixel comparison; every linked blitter remains an 80-clock slot.
- The fighting renderer's eight-pixel side strips are floor color. Captured
  intros retain the bottom of each post below Y=79. At the left edge, Joe loses
  29 non-floor pixels on rows 80..84; Honda and Sandman lose 32. The intro and
  fight also use different background sources and crowd phases. These are real
  rendering differences, not just a change in the opponent's position.
- `capture_bout_intros.py` explicitly samples at 15 fps. Sandman's wrapper also
  removes the denser entry tail. This cadence is baked into the source captures;
  making the card faster alone cannot restore the omitted animation updates.
- A private-emulator trace followed Joe and Sandman through the normal intro
  handoff and 360 subsequent fields each. After the first transition window,
  both advanced exactly 60 simulation updates per 60 fields. Maximum visible
  update burst was two. The reported temporary turbo sensation was not
  reproduced; the gameplay clock was left unchanged. This is not a physical
  hardware or SD latency measurement.

## SFA2 comparison

| Property | Punch-Out | SFA2 FIFO renderer |
|---|---|---|
| Visible width | 240 | 160 |
| Pixel clocks | 6 | 9 |
| SPI display encoding | 3 RGB332 pixels per dictionary byte in upper band | 2 palette pixels per byte |
| Actor composition | Opponent SPI row plus compiled Mac row during raster | Dirty spans composed into SPI back buffer |
| Background overlap | Clipped at Y=81 | Normal actor/background composition |
| Asset configuration inspected | Compatible with 128 KB | About 2.6 MB exported assets; framebuffers in banks 61/62 |

SFA2's nine-clock kernel would need 2,160 clocks for 240 visible pixels alone.
Our entire scanline is 1,820 clocks, including sync and audio. Copying that
kernel would require reducing width. Keep the six-clock triplet scanout and
borrow the compositor's restoration, transparency, and buffer-history rules.
Relevant SFA2 code is `fifo_display/main.c` (`Poses`, `Span`, `Row`) and
`fifo_display/scanout.s` (`WalkBlitRow`, `WalkSpiBlit`). SFA2 was read only.

## Offline prototype

`tools/analyze_crowd_compositor.py` decodes the actual resident atlas, restores
the ring, overlays nonzero opponent indices into the crowd strip, and encodes
and decodes the result with a triplet dictionary. It protects the HUD above
Y=48. Every resident pose was checked at five vertical positions and all three
triplet alignments: 6,915 cases and 132,768,000 pixels, losslessly. The largest
dictionary contained 130 entries. The current shared lookup has 108 entries
and its packed two-page SRAM arrangement cannot simply expand to 130.

The current upper framebuffer is 6,400 SPI bytes. A clean copy of only rows
48..79 costs 2,560 bytes, or 2,272 with simple row deduplication, rather than
another 6,400-byte screen. The pre-fix Sandman live layout has approximately
5,676 free bytes split across two regions after common-source consumption.
That suggests a strip compositor can fit; a second full-screen buffer cannot
be assumed to fit. Post rows, buffers, alignment, native entry-only artwork,
and palette tables still need explicit allocation. The existing 214-byte
intro margin refers to the earlier resident compressed-intro phase, not this
live-fight free-space estimate.

A straightforward three-page palette costs 768 SRAM bytes. Current static
SRAM is 3,852 bytes, leaving 244 before the stack. Palette/command scratch must
be reorganized; spending that stack margin is not a viable shortcut.

Timing also matters. A worst-case 64-pixel-wide actor across 32 crowd rows
requires roughly 1,024 sprite bytes plus 704 background bytes and 704 write
bytes, before dictionary lookup and transaction overhead. At sixteen clocks
per SPI byte that is already 38,912 clocks. Punch-Out renders 232 scanlines,
so its available foreground time is much smaller than SFA2's shorter raster.
The offline pixel proof is not a proof of 60 fps composition or AVR code fit.

## Recommended implementation order

1. Share the ring origin/background between introduction and fighting, and
   preserve posts through Y=84. Keep HUD clipping separate from crowd clipping.
2. Prototype a bounded dirty crowd strip with the existing six-clock display.
   Restore old actor bounds and composite new bounds, preserving transparent
   holes. Commit palette and row-address changes together at a safe boundary.
   Verify Bull's charge and each knockdown on the actual AVR emulator.
3. Replace baked intro framebuffer patches with native timed pose, position,
   palette, scroll, referee, and music events. Capture at 60 Hz. Confirm entry
   CHR modes and the artwork currently deferred for Soda/Macho; the existing
   fight atlas alone is not proof that all entrance art is present.
4. Load the expanded atlas before the live intro and retain it into the fight.
   This can remove both 15 fps video sampling and the second expansion stall.
   Larger RAM can keep more buffers/art resident. Prove the 128 KB lifetimes
   separately and retain a compatible path where needed.

Current flash has little room. A runtime compositor must be linked and measured
alongside removal/simplification of the old entry path; no net flash saving is
claimed from the offline prototype. No crowd renderer, ring transition fix, or
new intro player is published by this investigation. The tired-Mac asset fix
is built separately and verified before publication.

## Published tired-frame fix

The rebuilt cartridge uses 61,290 flash bytes (150 free) and 3,852 static SRAM
bytes. The corrected blitter adds sixteen bytes; reducing the pre-blitter pad
from sixteen to twelve bytes recovers four. Repeating the final byte into the
unused PF sector tail avoids one outer-compression literal. These changes put
Sandman's compressed fight at 39,936 bytes, preserving its 214-byte intro gap
without omitting frames or changing decoded artwork.

All fourteen rebuilt intros pass independent pixel/audio, split-history and
in-place expansion checks (112,863,360 pixels). A live emulator check shows
both complete pink tired poses, no SD reads during exhaustion, and 1,820-clock
scanlines. The tested code and loaded resources match the final cartridge.
`default/playable/tired-crowd-analysis-release-validation.json` binds these
checks to the final ELF and cartridge hashes. Hardware remains untested.

`tools/resident_lz_fast.c` is an optional host-only packing accelerator used
during the investigation. Twenty-four cases match the Python optimal encoder
byte for byte; generated release streams are independently round-tripped and
checked by the same resident asset verifier. It adds no AVR code or dependency
to the normal Python build.

## AVR compositor prototype and render-state saving

The playable renderer now reads the core state directly instead of retaining
the 74-byte `PunchOutRenderState` snapshot. `PO_Frame` accepts a null snapshot
pointer. The host regression compares every core byte for 16,800 paired updates
across all fourteen fights, with and without a snapshot. Normal punch lead-ins
and combo recovery still match the original ROM; the live referee/star/Honda
regressions and 1,820-clock scanline check pass. The cartridge uses 60,682 flash
bytes and 3,778 static SRAM bytes: 758 flash bytes free and 318 before stack.
This saves 608 flash bytes and 74 SRAM bytes. All SD resources remain identical
to the preceding release.

`tools/build_crowd_prototype.py` builds an independent AVR demo. Its AVR CPU
restores background spans, blends transparent native Bald Bull pixels, looks
up triplet codes in unused SRAM palette entries, and writes a back buffer.
A short interrupt-masked pointer update publishes the complete buffer. The
scanout latches that pointer once per field. The palette stays
fixed in this experiment. A/B changes between two poses; left/right selects
three adjacent X positions; Select toggles the automatic demonstration.

The default experiment renders 80 lines. `--full-raster` renders 232 lines to
measure the display's foreground-time pressure. The full version's two buffers
reside in SPI bank 1 and end at address 116,864, within a 128 KB chip. This is
not a complete fighter atlas allocation. Only the first 32 source rows of two
poses are composited; the lower full-raster region is a uniform floor. Demo
fixtures occupy 39,424 flash bytes to eliminate SD timing from the experiment.
Their size is not proposed as an addition to the playable cartridge.

The live AVR test verifies six complete front buffers (334,080 pixels in full
raster mode), their SRAM palette, unchanged source background, and all 232
1,820-clock scanlines. It exercises both back-buffer histories without trails.
See the demo's `emulator-validation.json` and `build-report.json`.

The first full-raster compositor needed eight video fields per update.
Restoring only the dirty span, reusing unchanged background triplets, removing
per-pixel division and caching inverse lookups reduced that to six fields.
That is still far too slow for fight integration, before adding simulation.
The 80-line result alone would have hidden this bottleneck. The demo therefore
remains separate: faster SPI/lookup work or a prepared-row approach is required,
as are variable codebooks, vertical movement, and full-game RAM allocation.
No claim of smooth full-fight crowd overlap is made yet.

An additional audit of every resident atlas row found at least 222 unused
byte-code entries in each fighter's 256-byte nibble-decoding palette. A future
triplet lookup can potentially share those entries while preserving every
byte code the body renderer reads. The fixed-palette demo does not use this
sharing yet; future palette publication must protect those occupied entries.
The audit is `default/playable/crowd-palette-usage-validation.json`.

Build and test the full-raster experiment with:

```
python tools/build_crowd_prototype.py --full-raster
python tools/test_crowd_prototype.py --full-raster
```

The test uses the private emulator API on port 19001. The demo cartridge is
`default/crowd-runtime-full-prototype/PUNCHOUT.UZE`; the regular playable build
remains `default/PUNCHOUT.UZE`. Hardware has not been tested.
Combined release evidence is in
`default/playable/crowd-prototype-release-validation.json`.


## Packed assembly and prepared-strip benchmark

The next prototype replaces per-pixel expansion with `src/CrowdBlend.s`, a
92-byte AVR routine that blends packed indexed pixels, including odd nibble
alignment and transparent edges. The inverse triplet lookup now uses an XOR
displacement hash and membership tags stored in unused palette entries. It
needs no additional SRAM and performs no SPI lookup reads. These holes belong
to this prototype's fixed palette; sharing with the game's resident atlas still
requires protecting every code the body renderer uses.

The current fixture uses Bald Bull native selectors 0 and 8, with distinct
44-pixel-wide crops, at three adjacent X positions. An assertion prevents
accidentally benchmarking identical cropped artwork. All source colors and
pixels are preserved.

`--prepared-rows` generates the six composited strips on the AVR before video
starts, then stores them in 3,072 SPI RAM bytes. No additional rendered animation
frames are baked into flash. Each cached strip includes the fixed union of the
three positions, so copying it restores transparent edges and the preceding
position in either back buffer. This is a small, fixed-key cache, not a general
solution for arbitrary poses and vertical positions.

On-demand composition now takes two to three video fields, down from six.
Under the full 232-line display load, the prepared benchmark publishes one
complete update every video field. The live test checks 36 presentations,
2,004,480 pixels, all 3,072 generated cache bytes, the unchanged clean source,
and all 232 scanlines at 1,820 clocks without overruns. Kernel tests execute
the actual linked AVR lookup for all 4,096 possible keys plus two out-of-range
values, and 128 packed-blend cases with memory guards and ABI checks. The
lookup takes at most 48 clocks for this fixture.

Run the separate benchmark with:

```
python tools/build_crowd_prototype.py --prepared-rows --benchmark
python tools/test_crowd_kernels.py --prepared-rows
python tools/test_crowd_prototype.py --prepared-rows
```

The cartridge is `default/crowd-runtime-prepared-prototype/PUNCHOUT.UZE`.
The adjacent build, kernel and emulator JSON reports describe the tested
artifact. Its embedded fixtures are experimental data, not a proposed flash
addition to the playable game. This still covers only the upper 32 source rows,
two poses and three X positions; it does not include fight simulation or the
full fighter atlas. The next integration work must establish cache coverage,
vertical placement and the complete 128 KB memory budget. Larger SPI RAM can
hold more prepared keys, but timing and capacity for full fights remain unproven.
The normal cartridge remains unchanged at 60,682 flash bytes, with 758 free.
