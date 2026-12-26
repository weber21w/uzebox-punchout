## Guard release, pending punches, finishing poses, and Mac count (2026-10-13)

The playable guard now preserves the NES two-field startup and twelve-field
second-Down window, then holds until release. A long-held guard or completed
block no longer treats the next Down press as a duck. A quick second Down in
the initial window still ducks. The existing eight-point guard defense remains.

New punch presses remain pending while held during recovery. They are consumed
when Mac becomes ready, including the frame his recovery ends. Release cancels
a pending press; a consumed held button never auto-repeats. This reuses the
MacActionVM last_input_pressed byte rather than increasing SRAM. Windups and
lag compensation are unchanged. This is a correction to the compact adapter,
not full integration of the native NES input/animation interpreters.

Tiger's original special already exits after five successful blocks. A regression
now releases Down for three fields after each block, re-blocks, verifies five
contacts, observes dizzy selector 204, and verifies the return to idle. The
sequence takes 473 simulated fields in this fixture. The guard bug prevented
reliable repeated blocks; misses are not converted into successful blocks.

Extraction now follows landed and missed contact branches. Added selectors 26
and 74 for both Bulls, and 26, 62, 70, 72 for Tiger. These are the original
finishing poses, not replacement art. The selector audit finds no absent art in
the sampled attack scripts for these fighters across outcomes 1 through 4.

Mac's count now reuses the resident referee walk/count poses, clipping the
unwanted standing-Mac portion below row 190. The referee enters at field 136;
the first count remains at field 233. The original GET UP! glyph mask occupies
256 previously unused bytes at SPI 22096 and flashes on a 32-field cadence.
The prompt starts near the original field 214. The glyph update inherits CHR
bank zero; its standalone pose default corrupts the final letters. The extracted
mask matches all 149 lit pixels of the supplied ROM capture. Count SFX are also
enabled for Mac's count. Referee compositing currently ends when Mac starts
rising so his fall/get-up drawing slot can be reused; this is a presentation
tradeoff, not a claim of exact complete NES count choreography.

Validation: combat tests cover guard release, short double-Down, pending punch
consumption/cancellation/no-repeat, Tiger's five blocks/dizzy, and prior combat
regressions. Lag tests cover 0..9 and clamp (the stale pre-uppercut test's star
windup expectation was corrected to the existing 43 fields). All 14 assets pass
41,722 source-row comparisons, table relocation, linked descriptors, and CRC.
The live count test observes referee poses and count digits, both prompt flash
states, Mac getting up, no extra SD reads, and 1,820-cycle visible scanlines.

Both playable ROMs are rebuilt: flash 59,944/61,440 (1,496 free), static SRAM
3,857 bytes unchanged. The new prompt does not enlarge the expanded common
SPI block. Run `tools/test_playable_combat.py`, `tools/test_playable_lag.py`,
`tools/test_playable_assets.py`, and `tools/test_mac_count_display.py`.

## Opponent count idle, Don I chain, and guard damage (2026-10-13)

The playable core now requests the opponent's idle state when Mac goes down,
then advances the idle frame script during his fall, count, and rise. Attack AI
remains locked. The existing get-up path replaces the interrupted attack pattern.
Previously this branch only advanced Mac, leaving the opponent's strike frozen.

Don Flamenco I now honors the alternating-hand continuation represented by ROM
bank 0 $9583 (`FE FE FD FF 02`). The initial wildcard pair opens the sequence;
successive punches must alternate hands at the same height. The original $5C4
budget (initially 96) bounds it, rather than the short $4B stun count. A wrong
hand disables continuation; the remaining ordinary stun links can still finish.
This targeted adapter does not implement other opponents' full combo grammars.

Strong punches that penetrate an established block now subtract the original
eight-point guard defense before adding the opponent's $5AF damage bonus.
Hippo's clean damage was not reduced: his initial profile bonus is 20, and the
first observed seven-strength clean hit takes Mac from 96 to 69 (27 damage).
The original fixed-bank contact routine at $815D/$8160 adds that same bonus.

Validation: host combat regressions include a 40-hit alternating Don I chain,
same-hand termination, all 14 opponent idle/count paths, and guard strengths
1..16. The separately translated native contact routine passes 23,033 ROM
differential cases (this is not a complete-bout parity claim). The playable
emulator checks a natural Mac knockdown, changing opponent idle poses, Mac's
falling poses, zero additional SD reads, and 1,820-cycle visible scanlines.
Run `tools/test_playable_combat.py` and `tools/test_count_idle_emulator.py`.

Rebuilt both normal PUNCHOUT.UZE files. Flash: 59,670/61,440 bytes (1,770 free);
static SRAM: 3,857 bytes, unchanged. Upper-screen experiments remain isolated.

## Byte-sized upper palette conversion (2026-10-12)

The isolated upper compositor replaces promoted 16-bit color extraction with
byte nibble operations, uses an AVR byte-sized triplet lookup, and computes
clipped division by three using the exact reciprocal for coordinates 0..242.
The reciprocal and nibble rewrite were exhaustively checked over their ranges.
The lookup still uses the same compact colors and the same 1,088 borrowed SRAM
bytes; no image quantization, palette reduction, or dropped frames were added.

The seven Sandman samples take [6, 6, 6, 6, 4, 2, 2] polled fields, including main-loop/vsync
alignment. Flash is 60,670 bytes (770 free), static
SRAM remains 3,857, and the measured untouched stack gap is
113 bytes. All seven reference frames and 30 synthetic
clipping/transparency/priority cases match exactly. SD reads remain zero, and
all checked visible scanlines remain 1,820 cycles without overruns.

This remains a host-assisted composition benchmark, not a finished entrance
player. Pose resolution, clean background, and priority are supplied by the
harness; restoration, pose decoding, animation, audio, and scheduling are not
timed. The four-field target and stall-free handoff are still unresolved.
Normal playable ROMs are unchanged. Reproduce with
`tools/build_native_raster_probe.py --upper-atlas` followed by
`tools/test_upper_atlas_probe.py`. See `default/upper-atlas-prototype/` for the
test-only ROM and reports; it must not be distributed as a playable build.

## Trimmed upper-atlas rows and compact blending (2026-10-12)

The isolated upper compositor now trims transparent atlas padding, uses compact
color indices internally, and blends pairs of pixels for uniform-priority rows.
The general per-pixel path remains for mixed priority. None of these changes
reduce the original artwork or alter the live playable build.

Instruction profiling of the previous worst sample identified pixel conversion
and blending as the largest work inside the compositor. Preserved diagnostic
files `upper-precompact-profile.json`, `upper-precompact-symbols.txt`, and
`upper-precompact-disassembly.txt` describe that older 60,378-byte build.

| Variant | Worst sampled update | Flash |
|---|---:|---:|
| Previous direct-atlas compositor | 12 fields | 60,378 bytes |
| Trimmed rows and compact working colors | 9 fields | 60,410 bytes |
| Uniform-priority pair blending | 8 fields | 60,700 bytes |

The seven Sandman samples take 7, 7, 8, 8, 5, 2, and 2 polled fields, including
main-loop/vsync alignment. The 68-row sample reads 992 atlas bytes instead of
2,176. The final code has 740 flash bytes free, unchanged static SRAM (3,857
bytes), and 108 untouched stack bytes in the measured run. No UI routines were
removed. The earlier shared descriptor preparer is still not linked alongside
this benchmark, so this is not a final integrated-player flash cost.

The original samples match exactly. Thirty extra synthetic cases cover left and
right clipping, completely offscreen rows, transparent pixels, uniform front
and back priority, and mixed priority. Neighboring rows are checked for stray
writes. Scanline profiling starts before composition, and all checked visible
lines remain at 1,820 cycles without overruns. Updates perform no SD reads.

Working tables borrow 1,088 existing SRAM bytes: 512 bytes at `po_storage+64`
for triplet-to-nibble conversion, 320 bytes at `po_lines+128` for the output
lookup, and the otherwise unused scene palette page at `0x400` for paired boxer
colors. The 16-byte compact boxer palette remains at `po_storage+600`.
The extra test colors expand the harness's triplet palette from 115 to 126;
they only exercise edge cases and are not required by Sandman's actual art.

Each 13-byte host-supplied upper-row command now contains a 16-bit source
address, flags, signed 16-bit x, and an eight-byte priority mask. Flags contain
the SPI bank in bit 0, byte-count-minus-one in bits 1–5, and priority mode in
bits 6–7 (front=0, back=1, per-pixel=2). Trimmed rows start on packed-byte
boundaries; runtime clipping handles a remaining half-byte at either edge.

Reproduction commands are unchanged. Add `--profile` to
`tools/test_upper_atlas_probe.py` to collect an instruction profile of sample
35 into `upper-profile.json`; its separate report is
`upper-profile-validation.json`. This mode still runs the synthetic checks.

Eight fields is still above the original four-field update budget. Host pose
resolution, clean-background supply, and priority preparation remain outside
the timing measurement, as do restoration, music and timeline scheduling.
The six-cycle scene raster still differs from fight pixel geometry. Do not
integrate or distribute this test ROM as the live entrance player. The normal
release and its entrance stall remain unchanged.

## Direct upper-atlas AVR experiment (2026-10-12)

The new isolated compositor draws Sandman's upper 80 rows directly from the
existing indexed4 fight/entrance atlas. It does not store a second upper-screen
animation. Seven sampled native states—including the initial position, walking,
partial clipping, and departure from the upper region—matched the original
RGB332 pixels exactly on AVR. The comparisons read the actual SPI framebuffer;
they are not inferred from host source data or screenshots.

| Variant | Worst sampled preparation | Linked flash |
|---|---:|---:|
| Binary-search triplet palette | 21 fields | 60,348 bytes |
| Compact-color lookup | 13 fields | 60,328 bytes |
| Lookup plus clipping once per row | 12 fields | 60,378 bytes |

The final samples took 11, 12, 12, 12, 9, 2, and 2 fields. Counts include
main-loop/vsync alignment. All visible scanlines stayed at 1,820 cycles without
overruns; updates made zero SD reads. Static SRAM remains 3,857 bytes and the
stack retained 111 untouched bytes. The complete existing game remains linked,
with 1,062 flash bytes free. The previous shared descriptor preparer is **not**
also linked, so this is not the final combined-player flash cost.

The lookup occupies 576 bytes in existing scratch buffers: a 256-byte RGB-to-
nibble map, 64 bucket offsets, and a 256-byte output table. The host assigns
compact color IDs deterministically until the table fits and verifies every
entry. All 14 captured upper palettes fit; they contain 8–10 RGB colors and
95–217 triplets. Only Sandman has been tested in this AVR compositor. These
scratch buffers conflict with normal fight scanout and need explicit lifetime
management in an integrated player.

This remains too slow for the original four-field transitions. It also excludes
pose decoding, background restoration/animation, music and timeline scheduling.
The host supplies resolved atlas addresses, original coordinates, priority masks
and a clean background before each sample. Priority opacity uses the floor-color
rule already validated for Sandman. The prototype uses the existing six-cycle
cropped scene raster; it does not yet match the fight renderer's alternating
five/six-cycle pixel geometry. It is **not ready for live entrance playback**.

Reproduce with CUzeBox API port 19001 running:

```
python -B tools/build_native_raster_probe.py --upper-atlas
python -B tools/test_upper_atlas_probe.py
python -B tools/upper_atlas_lookup.py
```

Outputs are isolated in `default/upper-atlas-prototype`. The test restores the
normal release ROM when it finishes. Do not distribute the experimental UZE;
copied fight payloads retain the release's compiled Mac-blitter addresses.
The release UZE files remain byte-identical. The entrance stall is not fixed.

## Upper-screen cache measurements (2026-10-12)

Two lossless upper-screen cache experiments were rejected for SPI size. These
are host-only measurements; neither changes the renderer or playable UZE.
Both use original Sandman captures and preserve sprite/background priority.

| Representation | Measured cost |
|---|---:|
| Full upper 80 rows in the background patch stream | 33,044 compressed stream bytes |
| Combined image estimate with that stream | 154,670 bytes (23,598 over 128 KiB) |
| Independently compressed overlay fragments | 18,219 pixel bytes + 6,164 directory bytes |
| Fragment timeline | 13,174 compressed bytes + 2,048 history bytes |
| Raw fragments with shared substrings/overlaps | 14,645 pixel bytes, before metadata/timeline |

The fragment version contains 1,541 distinct rows. Its serialized row pool and
timeline replay all 143 upper-screen states exactly: 2,745,600 RGB pixel bytes,
checked against the original captures. At most 1,456 fragment bytes need writing
for a state change, but that excludes reads, restoration sources, and background
animation work. This is **not an AVR timing measurement**. Even the raw shared
pixel pool alone exceeds the combined shared-atlas image's 7,616 free bytes.

Reproduce with `python -B tools/upper_cache_probe.py 11` and
`python -B tools/upper_strip_probe.py 11`. Outputs are isolated under
`default/upper-cache-prototype` and `default/upper-strip-prototype`. The first
probe records the expected allocation failure; its oversized image is not
emitted. The second emits diagnostic fragment/timeline files, not a playable
asset format. The background probe's new optional `cache_upper_rows` parameter
defaults to zero, preserving the existing shared-background asset generation.

Next work must reuse the resident opponent atlas during upper-screen drawing;
duplicating the upper animation is not a viable shortcut. Scanline timing,
native placement, combined playback, and the common-data handoff still need
implementation. Release flash remains 59,414 bytes, with 2,026 bytes free.

## Shared fight/entrance atlas prototype (2026-10-12)

The next prototype reuses the existing indexed4 fight rows and the existing
fight scanout instead of composing NES tiles during playback. The normal
playable build is unchanged; this is **not yet the live entrance player**.

The apparent Sandman/Glass Joe art mismatch was largely a palette conversion
difference. Entrance-specific palettes reproduce the original captured RGB332
colors exactly while retaining the existing row bytes. A complete pose need
not already exist: new descriptors can combine rows from different fight poses.
All Sandman and Tyson entrance rows can be reused without new pixel data.

`tools/build_shared_intro_atlas.py` builds all 14 opponent resources. It replays
their compressed three-plane row descriptors against the referenced fight rows
and verifies every unique entrance opponent image, without dropping poses.
Shared references are tied to each current PF file by SHA256. The resources
include per-pose palettes and the captured position/timing sequence:

| Fight | Opponent resource | New indexed4 row bytes |
|---|---:|---:|
| Glass Joe | 5,193 | 2,016 |
| Sandman | 3,247 | 0 |
| Tyson | 2,510 | 0 |
| Largest resource, Soda Popinski | 7,612 | 4,896 |

`src/shared_intro_prepare.inc` decodes those row descriptors into the existing
fight scanline commands. The AVR test exercised all 32 entrance poses across
Sandman, Tyson and Glass Joe, placed at a fixed supported floor position.
Prepared row addresses, positions and palette bytes matched the host oracle;
reconstructing pixels through those AVR-produced commands matched every pose.
Pose preparation took **two to three polled fields**. These bounds include
main-loop/vsync alignment and ring-map setup, and omit combined background,
timeline and audio work. They are not a full entrance playback measurement.

The unchanged fight ISR maintained **1,820 clocks per scanline**, with no
overruns or SD reads during the updates. The stack retained 111 untouched
bytes. Static SRAM is 3,857 bytes. This build links the **complete game** without
the earlier benchmark's UI omissions: **60,100 / 61,440 flash bytes**, leaving
**1,340 bytes**. It still includes the old live intro path. This is the current
prototype cost, not a final integrated flash estimate.

Sandman also has a concrete combined SPI image, `SI11.DAT`. It retains the full
96,768-byte expanded fight file at address 32768. The first 26,688 bytes hold
the shared opponent resource, compressed Mac/referee/background animation,
framebuffer, palette, row records, priority masks, music, and a 4 KiB history
buffer. Alignment is accounted for; **7,616 SPI bytes remain free**. Extra
runtime scratch or handoff requirements could consume some of that space.

The independent serialized-image replay reproduced **all 143 Sandman states:
7,962,240 pixel bytes**, including background animation and sprite priority.
The original music bytes and expanded fight bytes are unchanged. There are 105
background updates, 122 background triplet colors and 16 priority masks. This
is a complete host replay of the actual SPI image, not only a size estimate.

Remaining implementation:

- Draw the opponent over the upper HUD/ropes. Existing fight scanout starts at
  row 80, so the fixed-floor test does not solve the original entrance position.
- Run the background updates, priority masks, positions, and music together
  within the frame budget. The test currently selects poses from the host.
- Prepare the common data and perform the no-stall transition to gameplay.

No graphics were deliberately reduced. The released pre-fight stall remains
unresolved. The promising result is that pose preparation now uses the existing
renderer in a few fields, and the full Sandman scene data fits with headroom.

Reproduce with the current built PF files and CUzeBox API port 19001:

```text
python -B tools/build_shared_intro_atlas.py 0 1 2 3 4 5 6 7 8 9 10 11 12 13
python -B tools/shared_intro_background_probe.py 11
python -B tools/test_shared_intro_image.py 11
python -B tools/build_native_raster_probe.py --shared-atlas
python -B tools/test_shared_intro_probe.py 11 13 0
```

Assets/reports are in `default/shared-intro-assets/`; the AVR test ROM and report
are in `default/shared-intro-prototype/`. The experimental UZE contains copied
fight resources with release-specific Mac blitter addresses and must not be
used for ordinary gameplay. The emulator test restores the normal ROM afterward.

## Incremental native intro experiment (2026-10-12)

`src/native_intro_incremental.inc` now composes changed horizontal spans into a
fixed cropped framebuffer. The experiment is lossless in tested states, but is
**not fast enough for live intro playback**. The released game is unchanged.

The new tile lookup replaces four-byte sorted entries with a bank directory,
16 pages per bank, and two-byte pattern references. Each page stores a prefix
count and 16-bit membership mask; a population count selects the entry. Sandman
needs 1,390 bytes instead of 2,268, saving **878 SPI bytes** with identical tile
indices and mirror flags. All lookup entries are checked by the host fixture.

Fixed row extents remove framebuffer repacking during animation. Sandman's
framebuffer grows from 9,109 to 10,943 bytes. The palette and scanline commands
are initialized directly in their existing SRAM workspaces instead of retaining
duplicate SPI copies. A 464-byte SPI table holds per-row damage bounds and MMC2
latch state. Including expanded fight data, audio, timing, native patterns,
state stream, history, state buffer, and alignment, this experimental layout
leaves **895 SPI bytes free**. This does not reserve unknown additional space
that automatic damage tracking or common-data handoff might require.

The host layout check passes for 13 fights. Glass Joe uses 293 distinct RGB
triplets across its intro and needs palette changes; this fixed-global-palette
fixture intentionally rejects it. That is a missing implementation, not a
graphics reduction. The initial framebuffer/palette/commands and each update's
exact damage bounds/latch state are supplied by the test host. Automatic AVR
damage tracking is **not implemented**, so measured rendering times omit it.

Five Sandman updates, including walking and the final approach, reproduced
278,400 pixel bytes exactly on AVR. All 143 native states also matched while
stepping through the sequence, including after rendering reused decoder caches.
No SD reads occurred during updates. Scanlines remained 1,820 clocks without
overruns, and 90 stack bytes remained untouched in this limited test.

| Native state / field | First incremental version | Bounded-span version | Fields between captures |
|---|---:|---:|---:|
| 1 / 20 | 9 | 4 | 16 |
| 2 / 28 | 7 | 4 | 8 |
| 3 / 32 | 9 | 4 | 4 |
| 71 / 364 | 118 | 83 | 4 |
| 142 / 668 | 53 | 26 | 4 |

Times are whole-field polling bounds for composition, including vsync/main-loop
alignment; state decoding was separate (one or two fields for these updates).
The bounded version skips background tiles outside each changed span, rejects
nonintersecting sprites, and limits RGB conversion to that span. First-frame
setup, host damage computation, and audio servicing are outside this timing
test. Finished-frame correctness does not prove tear-free presentation.

Full replacement flash is **61,808 bytes: 368 over** the 61,440-byte limit,
before automatic damage tracking and integration. The diagnostic executable
uses 61,398 bytes only because unrelated title-selection and scene-animation
routines are omitted. It must not be treated as a fitting game build.

Reproduce with CUzeBox API port 19001:

```text
python -B tools/build_native_raster_probe.py --compose --incremental --budget-only
python -B tools/build_native_raster_probe.py --compose --incremental --compose-benchmark
python -B tools/test_native_incremental_probe.py 11
python -B tools/incremental_intro_fixture.py 0 1 2 3 4 5 6 7 8 9 10 11 12 13
```

Artifacts are in `default/native-incremental-prototype/`; the separate budget
link is in the corresponding `-budget` directory. The UZE is test-only and has
release-specific fight-payload blitter addresses. The test restores the normal
ROM in the emulator when it finishes.

The useful results are the smaller lookup and the fixed-row storage layout.
Further minor changes to this generic C tile compositor are unlikely to close
the measured gap. Before adding automatic damage tracking, investigate using
the existing fight blitters/atlas for entrance poses or a dedicated fast span
blitter. No graphics have been intentionally removed. The live pre-fight stall
and common-data expansion remain unresolved.

## Native intro compositor measurements (2026-10-12)

The full-frame native tile/sprite compositor is implemented as an isolated
reference in `src/native_intro_compose.inc`. **It is too slow for playback and
has not been connected to the playable game.** Native-state storage fitting
SPI RAM does not establish that composing those states is fast enough.

On AVR/CUzeBox, the first three consecutive states for Sandman and Joe reproduced
all 334,080 RGB332 pixel bytes exactly. Decode-compose-decode sequencing also
preserved the decompressor's shared output/consumer caches. There were no SD
reads during updates, visible scanlines stayed at 1,820 clocks with no overruns,
and the stack retained at least 100 untouched bytes in this limited test.
This is a six-state check, not all poses or the full roster. Tests compare the
finished framebuffer; tear-free presentation during composition is not proven.

Rendering each complete frame took 543 polled video fields for Sandman and 506
for Joe: approximately 9.1 and 8.4 seconds at 60 Hz. Bounds include main-loop
and vsync alignment. The generic per-row tile lookup, SPI reads, sprite merge,
and RGB-triplet lookup are far too expensive. Initial palettes are supplied by
the test host; runtime palette construction is still missing, so these timings
are already insufficient before that additional work.

Flash measurements, with the current full game linked:

| Variant | Flash bytes | Remaining / over 61,440 |
|---|---:|---:|
| Released game | 59,414 | 2,026 free |
| Raster and state decoder | 60,122 | 1,318 free |
| Compositor added alongside old intro path | 62,112 | 672 over |
| Compositor replacing old intro patch path | 61,820 | 380 over |
| **Diagnostic only:** also omit title selection and normal scene animation | 61,410 | 30 free |

The last row is only how the over-budget renderer was executed for measurement;
it is **not** a fitting game build. Its static SRAM is 3,855 bytes. Neither the
released game nor the earlier raster/decoder prototype was replaced.

`tools/analyze_intro_dirty_regions.py` measures exact pixel changes across all
14 existing RGB entrance captures. Sandman changes an average of 1,625.72 pixels
(2.92% of a 240-by-232 frame), but those pixels span 90.24 rows on average.
The maximum is 4,819 changed pixels over up to 172 rows. Redrawing complete dirty
rows alone will not solve this implementation's cost. The next candidate needs
small changed regions, fast tile/palette access, and restoration of old sprite
backgrounds. These statistics are host analysis, not a speed guarantee.

Reproduce this rejected performance probe with:

```text
python -B tools/build_native_raster_probe.py --compose
# Expected: flash-budget assertion at 61,820 bytes; no UZE is emitted.
python -B tools/build_native_raster_probe.py --compose --compose-benchmark
python -B tools/test_native_compositor_probe.py 11 0
python -B tools/analyze_intro_dirty_regions.py
```

Emulator tests require CUzeBox API port 19001. Results are in
`default/native-compositor-prototype/`. The UZE there is test-only and also
contains copied fight resources with release-specific Mac blitter addresses.
The roughly 3.5-second live fight handoff is **still unresolved**; common-data
preparation and the native playback path have not been integrated.

## Native intro AVR scanout and state decoding (2026-10-12)

The isolated AVR prototype now implements cropped triplet scanout and native
state decompression. It does **not** yet compose the native tiles/sprites into
the framebuffer or replace the live intro/handoff. The normal build is unchanged.

`src/native_intro_raster.inc` uses 1,160 bytes of the idle fight core for 232
five-byte scanline records. An exhaustive instruction test covers all 3,240
legal left/span combinations: 240 output pixels, exactly six clocks each.
CUzeBox confirmed 1,820 clocks on every visible line and matching unobscured
screen pixels for twelve captures spanning Joe, Soda, Sandman and Tyson. The
screenshot comparison excludes the emulator border/upper debug text and masks
its bottom-left notification area; the instruction test covers the complete
pixel loop. Native scanout deliberately gives the final pixel a full six clocks.

`src/native_intro_decode.inc` uses the existing byte-LZ decoder in SPI bank zero
and applies sparse byte deltas directly to the 2,345-byte state. Final partial
LZ blocks are bounded by the actual stream length. Sandman's 143 states and
Joe's 170 states reproduced every captured byte on AVR, with no SD reads during
updates and stable scanline timing. Updates completed within three polled video
fields. These polling bounds include main-loop/vsync alignment; they are not
decoder-only cycle measurements. Initial state setup took 11 fields for Sandman
and 10 for Joe and should happen before visible playback.

Combined experimental flash: 60,122 / 61,440 bytes
(1,318 remaining), static SRAM 3,857 bytes.
The final stack test retained 114 untouched bytes.
The raster-only experiment used 59,728 bytes, 314 above the release build.

The cycle-balanced raster needs one stored triplet even on an entirely solid
row. All 14 SPI layouts were regenerated with this requirement. Sandman's
worst framebuffer is now 9,109 bytes, and its complete aligned layout leaves
387 bytes (superseding the earlier 396-byte estimate below).

Rejected speed probes: absolute changed-byte writes increased Sandman's stream
from 5,830 to 11,540 bytes. Buffered delta application added 162 flash bytes,
reduced initial setup from 11 to 9 fields, but left the worst update at three
fields and changed the mean polling bound only from 1.718 to 1.711. The smaller
decoder remains selected.

Reproduce the isolated tests with:

```text
python -B tools/build_native_raster_probe.py
python -B tools/test_native_raster_cycles.py
python -B tools/test_native_raster_probe.py
python -B tools/test_native_decoder_probe.py
```

The emulator tests require CUzeBox's API on port 19001. Artifacts are under
`default/native-raster-prototype/`. Its UZE is a **test-only** ROM: the copied
fight resources retain release-build Mac blitter addresses. Do not publish it
as the playable game. The next required implementation is a compositor that
updates changed tiles/sprites within the remaining flash and video-field budget,
followed by common-data preparation and a verified no-stall handoff.

## Native intro storage prototype (2026-10-12)

This is an opt-in host prototype, not the active playable renderer. All 14
matchups have a concrete 128 KiB SPI image containing their **expanded PF** at
the existing address 32768 plus the complete captured intro. Sandman is the
tightest: 130,676 bytes including 192 bytes of decoder alignment, leaving
396 bytes. No original captured pixels or audio events were removed.

The format stores original NES nametables/OAM/palettes/registers as byte deltas,
skips zero runs, then uses the existing AVR byte-LZ codec. CHR patterns share
identical and mirrored tiles. The framebuffer omits uniform left/right margins
and uses five-byte scanline records. Sandman's framebuffer falls from 18,560 to
9,100 bytes. His state stream needs 5,830 compressed bytes and 2,048 history
bytes; zero-run preprocessing reduces decoded stream traffic from 335,335 to
24,867 bytes (state updates still require applying the nonzero deltas).

Host replay validated 1,920 native states / 106,905,600 pixel bytes across
all 14 matchups against the existing 15 Hz NES intro captures. Independent
resource replay also checked serialized tile lookup/flip flags, timestamps,
delta decoding, cropped scanlines, and encoded audio. The layout builder checks
non-overlapping address ranges and writes experimental PI00.DAT..PI13.DAT.
These files are **not** wired into build_playable.py or the UZE image.

Reproduce from the project directory:

```text
python -B tools/capture_native_intros.py
python -B tools/native_intro_prototype.py 0 1 2 3 4 5 6 7 8 9 10 11 12 13
python -B tools/native_intro_layout.py
python -B tools/test_native_intro_resource.py
```

Artifacts: `default/playable/native-intro/summary.json`, per-match layout and
prototype reports, PNI0 resources, and PIxx.DAT memory images.

Remaining work before integration: implement and cycle-test the AVR native-state
renderer and cropped scanline output, prove its SRAM placement and update timing
(the framebuffer is single buffered), and measure added flash. The common-data
block is still compressed inside PF and must also be handled at the handoff.
Therefore this does **not** yet fix the live pre-fight stall. The playable UZE,
59,414-byte flash use, and 2,026-byte flash headroom remain unchanged.

# Playable fight integration

Build with `make -C default` or `make -C default playable`. The primary output
is `default/PUNCHOUT.UZE`; a second copy is in `default/playable/PUNCHOUT.UZE`.
Keep the filename **PUNCHOUT.UZE** when copying it to the SD root. The game
requires 128 KiB SPI RAM and the cartridge file must remain on SD. No DAT files
need to be copied separately. `make -C default realtime` still builds the earlier
gallery and replaces the primary output with that gallery.

## Complete uppercut, combat timing, and memory work (2026-10-12)

Current cartridge: **59,414 / 61,440 flash bytes**, **2,026 free**;
**3,857 static SRAM bytes**, 239 before the stack. The complete-roster emulator
check leaves 81 untouched stack bytes; the Sandman entrance check leaves 90.
The two PUNCHOUT.UZE copies are identical (5,359,616 bytes).

Every original uppercut and guard pose is now included. The blitter generator
clusters shared drawing tails near their users and adds local delay ladders.
This saves 2,628 drawing-code bytes compared with the full-pose layout before
optimization. All 1,135 unique rows, 95 logical Mac/referee poses and 5,808 pose
rows match the ROM pixels and retain the exact 80-clock drawing slot. There is
no deliberate substitution of uppercut transition artwork. Presentation still
catches up simulation frames, so a one-field transition is not guaranteed to
appear in every rendered field.

Per-opponent address maps now reside inside the SPI bundle (header offset 28),
alongside their tables. Unreachable fallback scripts and pre-rendered opponent
names are omitted. Bytecode data is retained only when the explicit
`--spi-fight-vm` prototype is requested. The RNG uses exact bit permutations
instead of three 256-byte lookup pages, saving 768 SPI bytes per opponent;
9,728 tests still match the original $85E9 routine. This does not change the
known menu/initial-phase RNG differences.

Down starts the original two-field guard startup; hold to maintain guard.
Press Down again from ready guard to duck. Guard can cancel into punches and
lateral dodges. Successful ordinary blocks cost one heart and chip life,
preserve stars, and publish the original blocked-contact result. Great Tiger's
magic sequence now receives five block results and exits naturally. Repeated
hits use the original bounded combo count and 32-field stun window; the full
conditional $4C combo-extension behavior remains outside this adapter.
The star punch lasts 77 fields, with its contact at +43.

At round end the fighters freeze for 78 fields. The original two-pulse single
bell starts at +14 and lasts 64 fields, before the coach screen. Holding Select
during the pause applies the original next-round recovery table once per bout,
capped at 95 life. Select+Start during fighting opens the diagnostic selection;
Select alone is no longer a fight-reset shortcut.

The pre-fight stall is **not fixed**. Sandman still measures approximately
210 video fields at handoff, with zero SD reads. The blocking work is expansion
of the resident fight/common data. A two-decoder background prototype passed
byte safety checks but increased intro lateness from 56 to 118 fields. A larger
history-cache experiment was not accepted. Neither is in this cartridge.

An offline native-intro probe is a direction for replacing the costly captured
framebuffer patch format. For Sandman it found 530 unique CHR patterns (8,480
raw bytes), and a 4,496-byte zlib-compressed state-delta stream, compared with
56,280 bytes of current compressed pixel patches plus their history window.
Those figures exclude lookup metadata, timestamps, audio, current-state storage,
decoder history, framebuffer and runtime code. They do not yet prove a complete
zero-stall implementation fits. The next step is a complete layout and timed
tile/sprite renderer prototype, with original-pixel comparisons and a handoff
latency limit; changing compression alone has not solved this.

Validation: full roster (1820-clock lines, no fight SD reads), 229,376-frame
packed/native core parity, 41,722 source atlas rows, all 104,567,040 captured
intro pixel bytes and music, all linked Mac/referee pointers, original RNG,
uppercut presentation, and real round-two/three bell/Select/HUD transitions.

## HUD, recovery, sound, and initial idle fixes (2026-10-12)

The earlier cartridge used **61,228 / 61,440 flash bytes** (212 free) and
**3,857 static SRAM bytes** (239 before the stack). The full-roster emulator
run retains 88 untouched stack bytes; sampled intros retain 86. All intro/fight bundles remain resident;
the tightest bundle has 926 spare SPI bytes. This budget supersedes the
historical build measurements below.

The HUD replaces the actual small round digit at tile (29,4), including real
round-two and round-three transitions. Hearts below ten blank the tens tile.
Title selection updates only its changed eight-line strip with rendering kept
enabled. PRESS START is removed and LAG COMP is moved up to line 168.

Initial action selection previously overwrote the neutral animation reset
flag. Its zero timer wrapped to 255 and the opponent remained invisible until
another action replaced it. The reset now follows selection; every opponent
has valid neutral graphics within two gameplay frames. Honda also replaces
the interrupted pattern and delay after either fighter gets up.

Mac and opponent recovery use the original ROM refill tables, resident as a
128-byte block per fight. Mac's refill and restored hearts depend on the count;
opponent refill selects the original threshold/star/random alternatives and
get-up counts. TKO knockdowns are counted per round. This does not replace all
referee choreography or make Mac's existing mash/count pacing frame-exact.

Coach/opponent quote scripts now use vertical PPU transfers for the original
column-clear command, preserving MMC2 latch tiles and removing stale suffixes.
The original TITLE BOUT cards precede Honda 1, Bull 1, and Macho matchups; their
music is separate from the normal first-round matchup music.

Effects retain every used pulse, triangle, and noise channel. Their controls
are stored as byte deltas and restored before publication; this is lossless
and makes the larger sound set fit with all fighter art. The crowd sample
remains the existing four-bit/resampled approximation. A 76-byte crowd queue
covers more than two video fields; omitting unused effect-channel storage
restores stack headroom. The linked atomic audio copy takes 113 clocks, and
both noise/crowd mixer paths still take 40 clocks.

Internal common-data streams follow the ring map without sector padding.
Sandman's compressed intro supports a 13 KiB history window. Offline checks
verify all 104,567,040 intro pixel bytes, music, complete fight bytes, and safe
in-place expansion. No added graphical quantization or fight-time SD reads.

Regression tools include test_playable_idle_start.py,
test_playable_pattern_recovery.py, test_playable_refills.py (21,672 original-ROM
comparisons), test_playable_ring.py, and the existing roster/intro/audio suites.

## Opponent placement and visible counts (2026-10-11)

The opponent atlas now preserves the NES OAM vertical origin, including the
one-scanline OAM Y offset. It no longer centers all animation frames in the
ring or clamps ordinary motion according to the height of the enlarged atlas.
Normal poses are positioned independently of the atlas height.
The renderer still clips art above scanline 81; upper-ring rendering remains
separate work.

Opponent knockdowns now show Mac retreating and the original referee entering
and counting, including the 1ï¿½10 count bubbles. Recovery signals the original
frame script through RAM $BB: 3 begins rising, 0 waits at center, and 5 starts
the walk back into range. Combat stays locked until the script finishes with
$91=$83. Hippo remains a count-out. The existing simplified referee decision
rules still select the count at which a boxer rises; this is not a claim of
frame-exact NES referee logic or a complete referee exit/FIGHT sequence.

All 14 fight atlases contain the added rising and walking selectors. The
shared Mac/referee set has 79 poses and 896 unique executable pixel rows.
Its 3,171 row descriptors are stored as three byte planes in SPI RAM, with
four-byte pose headers. PFA4 header offset 44 points to the compressed shared
block, and byte 20 gives its decoded size in 256-byte blocks. At bout loading,
the existing byte-LZ decoder expands the block into SPI addresses 0ï¿½9983.
Opponent bytecode, including bank 4, also resides in SPI RAM. Count and recovery
perform no SD reads.

Pose preparation preserves executable row pointers throughout decoding. It
uses only the three opponent-address fields of each six-byte command for
in-place expansion. The opponent-input and Mac-input stages retry independently
if the video ISR overwrites their scanline scratch; short atomic writes protect
the two-byte executable row addresses. This prevents both invalid code pointers
and repeated whole-pose retries on larger boxers. The scanline row slot remains
80 cycles, and the scanline remains 1,820 cycles.

Current budget: **60,748 / 61,440 flash bytes**, **3,745 static SRAM bytes**,
and **140 bytes minimum measured stack gap during the full count/recovery test**.
All intro/fight bundles still fit 128 KiB SPI RAM; Sandman is the tightest at
98 spare bytes during the intro. Fight rendering has additional free space
once the intro framebuffer and history are no longer needed.

Validation: `test_knockdown_assets_emulator.py` now requires actual rising
poses and walking positions before combat resumes, plus Mac retreat/referee
poses and zero recovery SD reads. `test_playable_count_assets.py` verifies
all linked SPI row pointers and all fourteen NES vertical origins.
`test_packed_buffers.py` verifies that decoding preserves executable fields
for every pose and clipping position. The resident verifier checks all
104,567,040 captured intro pixel bytes, music, and complete fight expansions.

## Resident intros and complete bouts (2026-10-11)

The playable cartridge now loads one complete intro/fight bundle before the
intro starts. All fourteen bundles fit within 128 KiB SPI RAM, including exact
intro pixels and music plus the complete fight atlas, gameplay tables, fight
music, falls and get-ups. SD is not accessed during intro playback, at the
handoff, or for knockdowns. Other full-screen transitions still load their
resources from SD. This supersedes the earlier streaming investigation below.

The offline packer converts captured frames into relative-address framebuffer
patches and uses byte-aligned LZ tokens. Eight flag bits describe literals or
matches with a 14-bit distance. Lengths 3..5 use two bytes; longer matches use
an extra length byte. DEFLATE is used only by the offline compressor to find
matches; there is no Huffman decoder, note table or extra mixer on AVR. Graphics
retain the existing RGB332 palette and clipping policy without new quantization.

SPI layout during an intro: header at 0, palette at 512, framebuffer at 1280,
audio at 19968, then compressed patches. A 16/32 KiB decoded-command ring and
compressed complete fight occupy the upper bank. The ring is filled before
music/display start, then decoded ahead during available user time. Animation
age follows the video clock; there is no extra per-decoder-pass frame wait.
Payload spans copy in bulk from the consumer cache.

At the handoff, the fight expands in place to offset 32768 while the last intro
frame remains visible. The host verifier checks that every 256-byte output
write preserves unread compressed input. Fight row, descriptor, table, audio
and ring-map addresses all include this base. The fight renderer then follows
the same PFA4 path as before. This removes SD latency from the handoff, but
expansion still takes CPU time: the final intro frame is held temporarily.
Some dense intro patches can also run late; this is not exact NES timing yet.

The decoder reuses existing scene buffers: compressed input in sector[0..255],
consumer bytes in sector[256..511], decoder output in po_lines[0..255], twenty
bytes of decoder state at po_lines[256..275], and patch staging at [320..447].
The state overlay is checked at compile time. Decoder buffers require no additional static SRAM or
heap allocation. Budget totals include the fixed palette/command SRAM
reservation. Stack watermarks are measured emulator coverage, not a hardware
worst-case proof.

Flash savings preserve scanline timing: ring rows use eight-byte alignment with
post-link row-index biasing, and Mac's generated drawing branches are shortened
where reachable with compensating delays. All 666 Mac row programs are checked
for the same pixel stores and exact 77-cycle drawing path. The scene loop parser
now reads prepacked raw profile commands, reusing SD capacity to remove its old
small-window decoder. The Zelda3-derived 2A03 mixer remains in use.

Build with `make -C default playable` (or `tools/build_playable.py --code-only`
after assets exist). `test_resident_intros.py` checks all captured pixels/audio,
full fight bytes and expansion overlap. `test_bout_intros_emulator.py` verifies
live playback, full expanded SPI bytes, SD-read counters and scanline timing.
Make targets `playable-resident-test` and `playable-intros-emulator-test` run
these checks. The existing fight, knockdown, ring, profile, scene and audio tests remain part
of validation. See `default/playable/resident-bout-validation.json` for the
final cartridge hash, budgets and coverage. No physical-hardware test is claimed.

Final validated budget: 61336 / 61,440 flash bytes (104 free), 3746 static SRAM bytes including reserved buffers, and 149 untouched stack-margin bytes in the emulator suite. Minimum free SPI space is 4565 bytes. All 110 embedded resources and both cartridge copies match.

Measured playback limits: sampled intro patch lateness reached 26 fields. Handoff measurements bounded the final-frame hold at 180 fields (30-field sampling resolution). The hold is CPU decompression time; every checked intro and handoff performed zero SD reads.

## AVR compiler selection

The playable build uses native AVR tools on Windows and Linux/WSL. `AVR_BIN`
overrides the tool directory and is exported by Make to the Python builders.
The known GCC 7.3 installations are selected automatically: Arduino's Windows
package or `~/toolchains/avr-gcc-7.3/bin` on Linux. Otherwise tools come from
PATH. To select another installation, run `make AVR_BIN=/path/to/bin`.

GCC 7.3 is the validated size baseline. WSL's system GCC 5.4 produces 61,738
bytes with the same settings, exceeding the 61,440-byte application limit.
The flash check intentionally rejects that build.

## Script/animation correction

The prior playable scaffold could classify an attack while continuing the idle
animation. New `$90` requests now restart the frame stream, including the
original `$C46B` reset; the scheduler waits for neutral, and the `$B549/$B651`
completion handshake lets attack/recovery streams finish. Frame data now covers
the complete script regions and shared call targets instead of 96-byte windows.
Packed signed X/Y movement, repeated movement segments, and zero-byte command
continuations follow the ROM dispatcher. Presentation uses the live registers. Block and hurt reactions now finish through their original script completion
handshake, rather than being cut short by fixed 12/18-frame timers.

Incoming damage requires the script's `$98` contact handshake and `$B5` damage;
idling, tells and recovery alone cannot hit Mac. Contact consumes the handshake
once. Dodges now return the original `$98=$04` result, rather than ordinary
miss `$02`, and preserve that outcome in `$BD`. The original dodge path clears
`$B4/$B5` after contact. Soda Popinski and Super Macho Man demonstrably choose
different recovery continuations with this reply; some opponents share their
miss/dodge branch. Animation probability commands also receive a fresh `$18`
RNG byte every frame, rather than only when Mac lands a punch. The port still
uses its own random generator, so this is not NES random-sequence parity.

Screen movement subtracts the NES neutral anchor before applying the safe
floor clamp, avoiding signed-coordinate jumps around X=128.

Recovered contact art covers Kaiser `$46`, Soda `$50`, and Macho Man `$1A/$48`.
The tall uppercut extraction uses a wider negative Y unwrap interval. Sprite
bounds include the entire recovered pose. Bank 4 now includes every selector
used by the four hit-reaction streams; only exclusive entrance/scene selectors
remain deferred. Full persistent OAM replay still needs integration.

Validation includes 2,874 ROM dispatcher/countdown cases, 229,376 packed/full-RAM
frames, and a regression requiring each health loss to have a script contact.
These establish the repaired paths, not parity for the entire game.

## Timed profiles, signature attacks and audio corruption

The original $B069 profile scheduler is compiled offline into compact timed
writes stored with each matchup in SPI RAM. A 7,560-snapshot comparison covers
all fourteen matchups and three rounds. Pattern stream ranges now include later
entry points and merge overlapping data. The old generic contact bridge no
longer overrides these patterns after a hit or dodge.

Full-round host traces reach Honda rushes, Tiger teleport attacks, Bull charges
and Macho spins, with multiple original animation selectors in each signature
sequence. Hippo now requests $11..$14 reactions: a head hit in his opening drops
his shorts without reducing health, then body punches damage the exposed belly.
Opponent frame branches can read Mac's current native action ID. The frame probability branch now matches all 4,096 ROM input cases, fixing
a loop that could keep Bull preparing his charge indefinitely. Successful
hits also honor the original $BA immediate-knockout flag used in counter windows; a timed body-punch test verifies Bull's immediate knockdown.
These tests establish reachable sequences, not full native fight parity. Upper
movement remains clamped to the current renderer's working area.

The sound regression came from the Mac palette borrowing r16:r17 and leaving the
wide sprite blitter's discard pointer corrupted. Discarded pixels overwrote the
music decoder's SRAM. Restoring that pointer after every Mac row fixes the
corruption; two delay cycles pay for the restore and retain 1,820-cycle scanlines.
The audio regression checks decoded controls through repeated music loops and
while controller input animates Mac during a fight.

## Guard, recovery and Hippo correction

Punch windups now trigger the $C319 defense decision using the current
scheduler row, guard height, response delay and RNG. A 4,096-case comparison
checks the resulting state, counter flag and RNG against the ROM. Don Flamenco
1's blocked bait punch now completes its counterattack branch. Height changes
feed the original stance-delay path instead of leaving the guard fixed low.

Fixed block/hurt timeouts no longer interrupt scripts. Mac cannot restart a
punch during an unfinished reaction unless a combo window is open. Simulation
remains at 60 Hz; defense and recovery determine the pace rather than a global
slowdown. Regression tests distinguish repeated blocked body mashing from
successful head attacks and verify a complete hit-recovery sequence.

Hippo's belly opening now uses a bounded four-body-punch follow-up and the
profile's three-point combo damage. His script closes the opening; hitting
him cannot continually restart an unlimited vulnerability. The final-hit
recovery branch sees $4B=1. Four hits remove 12 of his 96 health in the test,
so a full-health Hippo cannot fall from one opening. His first knockdown ends
at the ten-count, with no get-up. This bounded adapter still does not claim
complete native combo timing or damage parity.

## Player contact and recovery correction

Mac now checks the current script's `$B6..$B9` defense slot for each hand and
punch height, using the ROM's normal punch strengths. A successful hit spends
no heart; a blocked or missed punch spends one, once per punch. Both lateral
dodges avoid a scripted contact. At zero hearts, successful dodges reduce the
32-point exhaustion meter using the opponent's original `$05A0` adjustment;
completion restores 25 hearts. This is exhaustion recovery, not a heart award
for every dodge while Mac still has hearts.

Glove defenses (`$08`) now dispatch the original `$85 + hand/height` block
reaction, and the AI waits for that script to finish. Evasion defenses (`$80+`) remain
misses. All 56 opponent/hand/height block streams have graphics coverage.

Stars use each opponent's ROM profile: `$5B0` initializes the landed-hit
countdown, `$5B1` reloads it, and `$5B4` supplies the extra-star probability
when Mac already holds a star. Glass Joe's first star requires 20 landed hits;
King Hippo's zero repeat value disables this award. Start spends one star,
star punches cannot award stars, the HUD caps at three, and taking a hit loses
one. The port uses its existing RNG and awards directly to the HUD; the original
floating-star animation, special counter opportunities and native combo rules
are still unconnected. These changes do not establish complete NES reward parity.

Neutral opponent silhouettes align with Mac in the atlas. The provisional
hit-reaction timer restores the fight anchor when it finishes, preventing
repeated reactions from drifting into the horizontal clamp. All four punch
impact images use the original ROM art; head poses retain the raised glove.
Landed normal punches now request the original `$8D + hand/height slot`
reaction (`$0D..$10`), replacing the unrelated `$03` state. Knockouts request
`$02`, and its graphics stream keeps running while the referee locks combat.
Mac accepts follow-up punches inside live combo windows, and otherwise waits
for the opponent reaction to finish. Full native combo/reward parity remains
unimplemented.

Mac's original pose set has grown from five to fourteen: four punch impacts,
two windup/recovery poses, left/right dodges, duck, two hurt stages, two down
poses and neutral. Every row is verified against ROM-derived pixels. Rendering
shares color registers, instruction tails and delay code, retaining the same
80-clock row slot. These are curated phases driven by the current action timer;
the full native Mac sequence interpreter is not connected. Star punch still
uses a head-punch stand-in, and entrance/get-up sequences remain simplified.

`test_playable_player.py` checks ROM profile values, landed-hit star counters,
star spending/caps/loss, natural guard windows, all 56 block reactions, four hits, anchor recovery,
both live dodge directions and all fourteen exhaustion adjustments.
`test_playable_rewards_emulator.py` isolates Joe's first-star counter with
unguarded body-punch fixtures, waits for full reaction recovery, spends the star
with Start, and checks Hippo's live block and scanline timing.
`test_playable_player_emulator.py` checks actual cartridge damage, the four
rendered punch selections, anchor bounds, controller-driven heart recovery,
and scanline timing. Some scaffold AI paths still wait without attacking;
profile recovery checks are separate from the live Kaiser trajectories.

## Presentation flow

The cartridge now connects 82 presentation resources: 68 static screens and 14 animated bout entrances. It opens with the original
Tyson challenge card, then the unrestricted fourteen-fight title selector.
Start shows the selected opponent's original profile; Start again plays the entrance, then enters the bout.
The title's Select shortcut still opens the existing fight preview.

Each opponent has separate first-round, round-two and round-three profiles.
Corners display an original advice line and preserve the full bout state in SRAM.
Start reloads the opponent resource and resumes rather than starting a new match.
KO, TKO and decision wins have distinct result cards; loss has its own result.
Start advances or retries. Three losses in the current run lead to game over.
Select on a presentation screen returns to the title and resets the run record.
Nothing is saved in EEPROM, and selecting any fight remains unrestricted.

Honda 1, Bull 1 and Macho wins lead through their respective championship cards.
The first two championships lead to training, then the next opponent. The world
championship leads through the newspaper and dream-fight cards to Tyson.
Beating Tyson enters the original twelve-card ending sequence and returns to the
title from THE END. Ending portraits advance automatically or with Start; the
ending music retains its decoder position between cards. Intro and title,
pre-fight/title-bout, results, championship, training, newspaper, dream-fight,
game-over and ending music use SD control streams through the existing mixer.

The current run's win/loss/KO digits are patched into profiles, championship
cards and THE END using per-screen digit dictionaries in SD data. Unimplemented
result-time and password fields are removed rather than displaying seeded values.
Matchup and corner portraits now animate using captured original OAM updates;
other result/cinematic layouts remain static. Advice
selection is deterministic; dialogue typing, scrolling, other cinematic movement,
sampled cheers/laughs and attract-mode playback
remain unfinished. The selected scene flow uses linear progression and retries,
not the original ranking/demotion rules. This build measures the complete screen
routing shell, not the final flash cost of those remaining features.

The host screen exporter honors low-table MMC2 latch switches, including the
portrait-to-logo switch on the Tyson challenge card. Profile text columns move
nine pixels inward before cropping; portraits and the central VS stay fixed.
The live record digits use the same inset. This changes SD assets only.

PSC2 resources use the existing lossless RGB332 triplet dictionary: 80 SPI bytes
per 240-pixel row, 232 rows and three 256-byte palette planes. Headers carry their
successor, optional duration, audio offset and optional digit atlas. All 82 entries
follow the fourteen fight entries in the PFB1 directory. Screen pixels, glyph
variants and scene music stay outside program flash. Each scene replaces SPI
contents while the fight is paused; no concurrent fight/screen residency is needed.

## Animated bout entrances

All fourteen first-round profiles now lead to the original entrance sequence:
the opponent starts high, performs the captured introduction, and approaches
while Mac walks up. The original NMI scripts are executed offline, including
music requests, and exported as RGB332 patches plus 60 Hz APU controls. The
fight timer stays frozen until a fresh playable match loads. Corners resume the
existing match without replaying the entrance.

Animation is sampled at 15 fps. Busy patch updates can trail the music by up to
31 video fields (about half a second). The handoff briefly reloads fight assets
from SD and restarts the resident fight track. Sampled DMC crowd/laugh audio is
still absent. This is captured presentation, not a live NES interpreter.

The fourteen entrances add 1,409,024 bytes of SD resources; the largest uses
130,048 of 131,072 SPI bytes. Compressed patch commands use the sector buffer
and temporarily borrow 320 bytes of the not-yet-started fight core. A fresh
match resets that workspace; between-round state never takes this path.
The shared loader and animation decoder bring flash to 61,254 bytes, 392 bytes
above the preceding ring-HUD build. Invisible edge tiles were pruned as part
of this change.

The fullscreen entrance supports poses above the floor. Live fights still
clamp fighters below line 80. Bull charges and knockouts need a separate live
upper-band renderer; no assumption that every combat pose stays below the
life gauges has been built into this entrance implementation.

`tools/test_bout_intros_emulator.py` checks all fourteen handoffs, sampled
pixels, music controls, frozen clocks, stack space and 1,820-cycle scanlines.
`tools/build_bout_intros.py` also replays every exported patch against its
captured source frame before packaging.

## Controls

- Title: Left/Right chooses any of the 14 fights; Up/Down changes LAG COMP; Start opens its profile, then Start begins the bout. Select opens the existing opponent preview.
- Corner: Start begins the next round.
- Selection: Left/Right chooses among all 14 opponents; Start begins the fight.
- A/B: right/left body punch; hold Up with A/B for head punches.
- Left/Right: dodge. Down: guard; press Down again from ready guard to duck. Up modifies punch height.
- Start during a fight: star punch, when stars are available.
- When Mac is down: tap A/B to get up.
- Select: once-per-bout recovery during the round-end bell pause. Select+Start: return to the diagnostic opponent selection and reset the bout.
- Presentation screens: Start continues; Select returns to title. The third loss leads to game over.

The original ring HUD shows both 48-pixel health bars, hearts, stars, score,
round, and elapsed round time. Its star/heart icons, POINTS/ROUND panels, ropes,
and crowd replace the former debug text. Knockdown instructions and debug
status text are no longer drawn over the ring. Selection is unrestricted practice;
all title choices are unlocked and no game state is saved to EEPROM. `NO_EEPROM_FORMAT=1` also removes the kernel startup formatter; the playable ELF contains no EEPROM read/write functions.

## What is connected

The existing `PO_StartMatch` / `PO_SetInput` / `PO_Frame` scaffold drives the
renderer: all opponent banks, contacts, rewards, Mac actions, health, hearts,
stars, knockdown/getup/referee logic, rounds, and result transitions. This
preserves that scaffold's provisional behavior; it does not claim NES parity.
The separately developed native scheduler fragments are not a complete loop
and are not mixed with the provisional core on the same state.

Both fighters are clamped to the current renderer's safe floor area below
Y=80. The upper 80 lines contain the original ring and live HUD. Side graphics
below that band remain plain floor. Opponent graphics select the first
extracted representative for each available selector and retain the previous
pose when a selector has no extracted art. This is not complete ordered OAM
replay. Mac uses separate original left/right body and head impact poses, including the raised glove; defensive and hurt actions now select original poses, while timing and knockdown
placement remain simplified. Sound effects, original
dialogue/cutscene animation, blocking input and full animations remain unfinished.

Fight updates use the video counter at 60 Hz, with up to eight simulation steps
per presentation. Heavy scenes can display fewer than 60 distinct updates per
second. Row commands are rebuilt only after a fresh vertical blank; SD reads
occur only while loading an opponent or static screen. The four-voice 2A03 mixer now plays music from SPI RAM.

## Completion-budget audit

Run `python tools/audit_final_flash.py --music` to regenerate
`default/playable/final-budget/audit.json`. It records the current cartridge
hash and compiles isolated ordinary-HSYNC mixer objects; it does not modify
or replace the playable cartridge.

| Item | Bytes | Storage / confidence |
| --- | ---: | --- |
| Current playable code/data | 61,020 | Linked flash measurement |
| Application flash capacity | 61,440 | Bootloader excluded |
| Remaining application flash | 420 | Current build only |
| Four-voice ordinary mixer | 552 | Assembled object text |
| Zelda five-voice ordinary mixer | 736 | Assembled object text; +184 |
| All inventoried music streams | 72,267 | SD/SPI; 24 unique outputs from 29 request IDs |
| Seven DMC request streams | 9,287 | Estimated SD/SPI bytes with 4-bit conversion and seven 3-byte index entries |

Music requests 1..31 were run through the original driver; 27/28 are explicit
stop commands. All 29 exported streams round-trip to the existing exporter's
four-voice controls. Identical outputs are deduplicated, including the short
silent outputs. This does not establish event labels, original synthesis
accuracy, or cover the separate F0/F1 sound-effect request channels.

The original sample driver at $8025 was executed for requests 1..7. Request 1
hardware-loops; request 2 chains through 3,4,5,6 at 14-field intervals. Other
starting points enter the corresponding suffix of that chain. Each request
also has an early-stop timer, so its full descriptor duration is not necessarily
its audible duration. The one-pass converted-size estimate excludes repeats
and gaps; a runtime sequencer must preserve those. Request 1 alone estimates
5,640 bytes. Per-opponent event labels, continuous DAC state, actual conversion
quality and representable delta range still need validation. These are resource
sizes, not flash additions, and do not imply all samples must coexist in SPI.

The +184 ordinary-mixer measurement excludes the renderer-specific visible
hook, external PCM state, sample controls, and loader. It is NOT the total
cost of adding samples. Zelda's normal hook takes 217 cycles versus our 175;
the extra 42 cycles must be accommodated while retaining 1,820-cycle scanlines.

**Final flash remains unmeasured.** The missing pieces requiring a linked,
timing-tested implementation are the visible sample hook, sample sequence and
priority controls, phase-specific resource loading/retained poses, SFX channel
arbitration, original scene animation/dialogue/attract playback, and the upper-screen
renderer plus missing fighter animation code. Static screen pixels, music and
sample payloads should remain resource data. The current 102-byte margin is
the shared budget for all additional executable code, not a confirmed surplus
after those features. The audit deliberately emits `final_flash_bytes: null`
until those costs are measured.

## SPI fight-bytecode prototype (opt-in)

The C291 guard-height and C4E7 animation/timer routines have an experimental
300-byte accumulator-bytecode implementation. Enable it with
`python tools/build_playable.py --code-only --spi-fight-vm`; normal builds use
the native C routines. The prototype uses the active opponent's SPI resource,
the existing 16-byte table cache and interrupt retries. Its small flash
interpreter provides loads/stores, arithmetic, bit operations, two scratch
registers and branches. This is a prototype of two gates, not the whole engine.

`tools/build_fight_bytecode.py` assembles named labels and emits source arrays;
full builds regenerate them before relocation. The shared resource layout
retains the 300-byte program for reproducible code-only A/B builds. Macho Man
still occupies 129,536 bytes after sector padding. Static SRAM is unchanged.

The saved A/B builds use identical menus/resources: 56,646 bytes native versus
56,456 bytecode, **190 bytes net code saving including the interpreter**.
Both contain the bytecode table mappings. A later title-wait fix adds 14 bytes
without changing the fight code; that earlier native build was 56,660 bytes. The current screen-flow build is measured below.

State equivalence passes 400,000 randomized/boundary gate transitions and
229,376 whole-core frames across all fights and four input scenarios. Timing
is the blocker: over 360 video fields, native simulation advanced 359-360 ticks
in Joe/Hippo/Macho samples, while bytecode advanced 341/360/357. Missed
presentation counts increased from 180 to 283-300. Profiled gates plus shared
table/RAM/SPI helpers rose from roughly 5,300-6,100 to 15,700-18,800 cycles per
tick. Those helper totals include other callers and exclude interrupt cycles;
they are not isolated whole-engine or worst-case measurements. The prototype
therefore stays disabled in the playable cartridge. Further conversion needs
cheaper instruction fetch/dispatch or coarser operations, then new timing tests.

## Memory layout and budget

The complete static screen shell adds **504 flash bytes** and **5 SRAM bytes**
to the preceding 56,660/3,636-byte build. Its 68 screen resources occupy
**1,627,648 SD bytes**; the largest screen is **40,448 SPI bytes** (title).

Current AVR build: **61,020 bytes flash**, leaving **420 bytes** in the 60 KiB
application region. Static SRAM is **3,660 bytes**, leaving **436 bytes before
stack**. The latest screen-flow run retained **188 bytes** of untouched stack
space; individual validation reports retain their own measured watermarks.
The renderer retains 1,820-cycle scanlines. Mac blitters share nested instruction
tails and delay padding while keeping each scanout slot at 80 cycles. The host
compiler checks original pixel stores and exact timing, and chooses the smallest
of raster, frequency and grouped store orderings. The current 33-pose drawing
code occupies 13,974 bytes. ROM CHR lookup metadata is omitted from the atlas
cartridge; host extraction/validation retains it.

Fight tables are relocated from their C declarations into virtual addresses at
build time. Selected common tables and bank-four frame-command tables stay in flash; active
opponent tables sit alongside its graphics in SPI RAM. A 16-byte SRAM cache
accelerates table reads and retries reads interrupted by video scanout. The
largest opponent resource occupies **131,072 bytes** of the 131,072-byte SPI capacity.

The legacy core's zero page, $300 page, and $4D0..$5FF workspace are packed into
816 SRAM bytes. Generated build copies adapt accesses; the original core source
and its full-RAM test path share the corrected logic. Seven-byte scanline commands are
expanded backward in place from SPI descriptors during vertical blank. PFA2 pose
descriptors delta-code three columns and LZ-compress them independently, then
decode directly into the interleaved command buffer;
byte-aligned overlapping sprite rows share storage without changing pixels.
The color ring HUD uses 3,766 bytes of shared RGB rows, eight-row tile
descriptors, and dynamic digit/bar selectors (before alignment). Each opponent
resource carries a 320-byte ring map at the PFA2 header's 32-bit offset 40;
sector padding adds 512 bytes per opponent. Maps expand backwards into the
existing 642-byte SD-buffer/tile-map union. There is no additional static SRAM.
Two tiles per renderer loop keep code size small. The HUD uses 1,395 pixel
clocks, centered over the 1,320-clock fighter band, so the top band is about
5.7% wider. Both bands retain exactly 1,820 clocks per line and the same mixer.
The ring art uses the common Glass Joe ring palette with the current opponent's
floor color at the crowd edges. Health drains at two HP per pixel.

A solid-floor scanline can avoid sprite work when neither boxer contributes
pixels. Returning those cycles to foreground code is not yet implemented: the
current video call renders the entire field inside one interrupt. A future
segmented renderer must preserve scanline/pipeline state, resume on HSYNC, and
use a timed interrupt to blank the DAC at the end of a solid active line.
Leaving the floor color on through horizontal blanking is not sufficient.

## Music pipeline

`src/2a03_inline.s` is copied from `../Zelda3/2a03_inline.s`. The playable
build selects `SOUND_MIXER=3`; the prior playable build selected the silent
mixer, so there was no stock player or wave table left to remove. Neither the
stock Uzebox music engine nor Zelda3's register-conversion C layer is linked.

`tools/extract_playable_audio.py` runs the user's ROM's bank-8 sound driver on
the host. Zelda3's offline APU model resolves note periods, envelopes, length
and linear counters into fourteen oscillator controls. SPI records contain a
frame duration, a changed-byte mask and the changed controls. This is a small
control-stream decoder, not a target-side 6502 or NES music interpreter.

The three in-bout tracks reside beside the current opponent: fight, opponent
down and Mac down (**6,119 bytes**, including the directory). Win/loss music
loads with its screen resource. The complete five-track stream remains
**7,701 bytes**.
The three repeating tracks loop at the original driver's explicit restart;
win/loss tracks end in silence. Opponent selection is silent. No music reads
from SD occur during a bout. This pass does not include punch effects or DMC
crowd/laugh/grunt samples. Menu and cutscene music now use their own scene resources. The
four-voice synthesis retains Zelda3's approximate APU behavior.

A VSYNC callback consumes controls independently of presentation cadence. It
defers while foreground SPI is selected, then catches up pending fields.
Complete control states are published in a short atomic window clear of the
next sync edge. The body-line mixer uses its otherwise idle front-porch cycles
to fetch the next sprite command and launch the SPI read; both normal and
visible synthesis preserve the 1,820-cycle scanline contract. Video-interrupted
foreground reads retry, as the fight-table adapter already does.

## Validation and rebuilding

- `python tools/test_fight_bytecode.py`: 400,000 native/bytecode state comparisons.
- `python tools/test_playable_title_emulator.py`: all fourteen visible choices,
  wraparound, direct start, unchanged EEPROM and absent EEPROM symbols.
- `python tools/benchmark_fight_bytecode.py`: saved native/bytecode A/B cartridges
  under `default/playable/bytecode-native` and `bytecode-enabled`.


- `python tools/test_playable_specials_emulator.py`: requested Bull charge, timed body counter and scanline timing in the AVR cartridge.
- `python tools/test_playable_defense.py`: 4,096 guard decisions compared with the ROM.
- `python tools/test_playable_recovery.py`: Don bait/counter, Hippo recovery/count-out, scripted stun, guards and usable openings.
- `python tools/test_playable_recovery_emulator.py`: Don and Hippo behavioral checks in the cartridge.
- `python tools/test_playable_branches.py`: all 4,096 RNG/condition cases against the ROM.
- `python tools/test_playable_profiles.py`: 7,560 snapshots against the ROM profile scheduler.
- `python tools/test_playable_specials.py`: full-round signature-script/animation coverage and controller-timed Hippo weakness.
- `python tools/test_playable_animations.py`: 56 opponent hand/height reaction
  paths, plus graphics during a locked opponent count.
- `python tools/test_playable_mac.py`: 823 pose rows / 527 unique drawing routines,
  exact ROM pixels and the 80-clock slot.
- `python tools/test_playable_animations_emulator.py`: controller dodge/duck,
  fixture hurt/down/windup poses and scanline timing.

- `python tools/test_playable_scenes.py`: 82 presentation payloads, dictionary bounds,
  embedded scene music and cartridge CRC.
- `python tools/test_playable_scenes_emulator.py`: all 68 screen rasters,
  paused corner state, retained health/hearts/stars, held-Start confirmation,
  clock expiry, round-three decisions, retry/advance, championship paths, all ending
  cards, music continuity, live record digits, game over and stack watermark.

- `make -C default playable-core-test`: packed/full core equivalence across
  229,376 simulated frames, all 14 opponents and four input scenarios.
- `python tools/test_playable_assets.py`: all 49,504 mapped source rows,
  relocated table bytes, SPI bounds, resource directory and cartridge CRC.
- `make -C default playable-test`: isolated CUzeBox API on localhost:19001;
  controller exercise across every opponent, loading transitions, simulation
  cadence, all 232 active scanlines per opponent and stack watermark.
- `make -C default playable-audio-test`: all 3,134 extracted control frames,
  event durations, loop/stop markers and absence of stock player symbols.
- `make -C default playable-audio-emulator-test`: the three resident bout tracks, repeated
  loops, one-shot endings, PWM activity/silence, scanline timing and no SD reads.
- `make -C default playable-flow-test`: natural knockdown/getup/loss/retry;
  controlled state fixtures check round advancement and winning-result navigation;
  also checks knockdown/loss/win music selection.

The emulator test loads the cartridge, drives its controls, and leaves the
dedicated instance paused. Reports live in `default/playable/`. Physical
hardware has not yet been tested. Generated C copies, table images, graphics,
ELF/map and intermediate objects are rebuildable; edit the source adapters and
runtime includes under `src/`, or the `tools/build_playable*.py` builders.

After a successful full build, `python tools/build_playable.py --code-only`
can rebuild runtime changes while reusing existing generated tables and assets.
Use a full build after changing extractors, packing, source tables or the ROM.







## FCEUX fidelity baseline (2026-10-11)

Use `python tools/run_fidelity_reference.py` on Windows to run the supplied
`assets/fceux64.exe` in an isolated runtime directory. It records 3,600 NES
frames from power-on with Start presses only, without game RAM writes. The
runner then builds the portable fight-core trace and compares it with the
original. FCEUX exits after capture. The cartridge is not rebuilt or changed.
The Lua command-line interface follows the official documentation:
https://fceux.com/web/help/CommandLineOptions.html

Evidence is in `build/fidelity-reference/`: ROM/emulator/source hashes,
per-frame RAM, event log, screenshots, portable-core trace, and `comparison.json`.
`tools/compare_fidelity_reference.py` regenerates the comparison from those
files. Current coverage is **Glass Joe, round one, no input**. This compares
original NES behavior against the host fight core and exported intro, not a
simultaneous AVR run. Different RNGs prevent exact later attack-order claims.

Measured findings:

- All 165 exported intro position/pose samples match the NES trace after a
  single 1,250-frame boot offset. All three music request times and IDs match.
  This validates the source sequence, not the port's 15 fps delivery timing.
- The original clock advances a displayed second every approximately 20.1
  active fields. The port uses 60. Joe enters opening state $19 at field 805
  after clock activation; the core enters it at field 2,340. Restore the
  original accelerated clock and script-controlled pause behavior first.
- Joe's first clean hit subtracts 11 HP in the original versus 7 in the core.
  Check original per-opponent damage initialization before tuning values.
- Diagnostic pixel comparison covers 165 intro frames. After cropping and
  per-frame color mapping, mean mismatch is about 380 of 53,760 pixels;
  maximum is 1,142. This mapping can hide color errors, and sprite limits and
  screen/RAM phase differ. It is not certification of pixel-perfect output.

Fidelity priorities are fight rules and timing (contact windows, guard,
dodge, recovery, stars, damage, knockdowns), then recognizable special moves
and their upper-screen geometry, then intro/handoff/audio presentation.
Preserve original script data wherever it is affordable. Cropping/insetting
for 240 pixels, RGB332 color, SPI resource swaps, and sampled intro animation
remain reasonable hardware tradeoffs. NES sprite dropout, exact random
sequences, and subtle cosmetic timing should not consume scarce flash ahead
of consequential gameplay defects. Any timing/damage correction needs both a
reference test and cartridge timing/stack checks before replacing the build.

The baseline establishes differences; it does not fix them or certify the
other thirteen bouts, later rounds, controlled-input interactions, or endings.

## Reference-driven clock and damage correction

The countdown adapter now uses the original 16-bit profile rate (one displayed
second per 25,600 fractional units). Rates come from each opponent's selected
round table. Fractional carry persists between seconds; frame scripts retain
ownership of the clock-pause flag instead of round flow clearing it each frame.
The HUD still shows elapsed time and existing corner/countdown adapters remain.
Clean incoming hits now add the original $05AF profile bonus to $B5 strength,
matching the $815D path. This does not implement every native defense or
simultaneous-punch case.

The current Joe FCEUX baseline matches every early displayed-second transition
and 11-HP first-hit damage. His opening state begins on core frame 804 versus
reference frame 805 (the core trace starts after its first tick). First actual
contact remains at core frame 1,013 versus reference 985. RNG/initial idle
alignment and subsequent contact/recovery timing still need comparison; this
is not complete fight parity.

`tools/test_playable_clock_reference.py` passes 3,024 direct comparisons with
ROM $8759 across all fourteen matchups and three rounds, including fractional
carry, minute rollover, pause, disabled clock and expiry. The recovery test
also verifies that a script pause survives full core frames and resumes at the
original cadence. Packed/full-RAM equivalence passes 229,376 frames. All fourteen
AVR opponents retain 1,820-cycle scanlines and a 216-byte minimum untouched
stack gap; knockdown/getup/retry/round flow regressions pass.

These corrections add 84 flash bytes: current total 61,338, leaving 102 bytes.
SRAM remains 3,653 bytes. The earlier FCEUX baseline findings above describe
the pre-correction build; `comparison.json` contains the current measurements.


## RNG, input timing, and HUD update (2026-10-11)

The original $85E9 RNG calculation replaces xorshift. A 9,728-case ROM comparison
checks both output bytes, including both incoming carry states. This does not
reproduce title/menu RNG advancement or every consumer rotation; selected bouts
still begin with fresh state. The controlled Joe reference now reaches the first
clean hit at port frame 984 versus NES 985 (the traces have a one-frame origin
offset), for 11 damage. Earlier timing measurements above are historical.

Normal punch contact occurs 9 frames after accepted left-body input, 11 for
right body, and 10 for either head punch. Controlled FCEUX head contacts match
at the normalized frame and deal 5 damage. Mac's full recovery/animation timing
still needs further comparison.

The title now displays `LAG COMP: X`. Left/Right choose a fight; Up/Down change
compensation from 0 through 9 frames, wrapping in either direction. Power-on
always defaults to 0 (original windups). The `po_lag_comp` byte persists across
bouts/title returns but is not saved to EEPROM. Compensation advances normal
and star punch contact by that many 60 Hz gameplay frames, preserving the active
window and the remaining recovery. Dodge/duck already take effect on the accepted
input frame in this port; their timing and action locks are unchanged. This is
an optional gameplay timing adjustment, not a measurement of display latency.

Timer glyphs now have the original blue panel background. Score/heart/star digits
retain their existing backgrounds, and the round digit uses blue behind its strokes.
The HUD test checks timer pixels as well as all 268,800 original ring pixels.

RNG/core, match-selection, fallback-opponent and bytecode tables reside in SPI.
The ring map now uses the audio resource's unused sector tail instead of starting
a separate padded sector. Maximum resource size remains 131,072 bytes.

The supplied `assets/tas.fm2` was played read-only for all 66,161 frames in FCEUX.
Its recorded ROM checksum differs from the local ROM and playback remained on
Glass Joe, so it is not a synchronized full-game reference for this ROM.
See `build/fidelity-reference/tas/validation.json` for checksums and capture scope.


## Mac knockdown presentation correction (2026-10-11)

The old renderer toggled ROM poses 96/97 every sixteen ticks for the entire count.
These were not the normal knockdown fall. The local FCEUX capture shows Mac pose
47 at +1, 48 at +7, 51 at +10, 59 at +14, 60 at +18, 61 at +26, 62 at +33,
63 at +39 and 64 at +44 after health reaches zero. Pose 64 is outside the captured
224-line NES picture. Referee count poses begin around +233 and recur every 35
fields. This is a local first-Joe-knockdown observation, not a claim of every
opponent/knockdown variant being identical.

The playable renderer now uses existing hurt art for the initial recoil, original
pose 60 for the downward fall, and blank pose 64 while down. It preserves the ROM
vertical origin rather than clamping down art onto the floor, and stops alternating
poses during the count. A compact 32-frame reverse presentation precedes restored
health and unlocked combat. The clock remains stopped throughout. This rising
sequence is an approximation, not the full original get-up script.

Mac's first count begins after 233 simulation frames; subsequent counts are 35
frames apart. Existing mash thresholds and minimum get-up count remain provisional.
The referee entrance/count graphics and opponent retreat are still missing.
A fuller art selection exceeded flash, so this pass prioritizes the fall direction,
offscreen down state, count pacing, and visible get-up over all intermediate poses.

The cartridge is 61,288 flash bytes, with 152 free and 3,654 static SRAM bytes.
Tests cover count/KO timing, a 32-frame locked rise, natural controller get-up and
loss/retry, original pixels for the included Mac poses, and 1,820-cycle live scanlines.


## Flash savings and complete observed fall (2026-10-11)

Before the bootloader/portrait-animation pass, the cartridge measured 59,740 flash bytes (1,700 free), with unchanged
3,654-byte static SRAM and 128 KiB maximum SPI use. Incremental linked measurements:

| Build | Flash bytes | Change |
| --- | ---: | ---: |
| Previous shortened fall | 61,288 | baseline |
| Fixed-roster scheduler specialization | 60,340 | -948 |
| Grouped Mac pixel-store suffixes | 57,562 | -2,778 |
| All observed fall poses and timing | 59,740 | +2,178 |

`PO_COMPLETE_ROSTER` is enabled only for the fourteen-fight cartridge. It lets
GCC remove the old placeholder-event fallback and unreachable initialization
branches. General/reference builds retain them. The equivalence test asserts
that every selectable bank/matchup has a decoded scheduler, then compares the
specialized packed core against the general native core over 229,376 frames.

The drawing compiler now recursively groups rows by shared stores before choosing
instruction order. Each row writes distinct pixels, so order can change without
changing its image. The builder chooses the smallest of raster, global-frequency,
and grouped orders. It verifies every emitted store, return, relative jump and
77-cycle body (80 cycles including the caller). There is no runtime decompressor
or added SPI traffic. The final 21-pose set uses 11,952 drawing bytes; the same
set would take 14,886 with the previous frequency ordering.

This recovers 3,726 bytes before adding art, enough to replace the shortened fall.
The linked lookup now matches all 44 captured NES falling frames: ROM poses
47, 48, 51, 59, 60, 61, 62, 63, and 64, at their original positions and durations.
The fatal-hit frame preserves the last displayed pose. Pose 64 remains offscreen.
The earlier art compromise described above is superseded for this fall sequence.

This does not yet reproduce the entire knockdown event exactly. The referee's
entrance/count graphics, opponent retreat, original get-up decision logic and
get-up animation remain work. The current rise reverses a subset of the fall.
Presentation still uses the existing rendering cadence; the reference match is
for the simulation-frame pose selection and included ROM pixels.

Measurements and reproducible art-cost exploration are in
`default/playable/flash-savings/` and `tools/measure_knockdown_flash.py`.
The prior cartridge is retained there as `before-PUNCHOUT.UZE`.


## Bootloader SD and animated matchup portraits (2026-10-11)

Default builds now use `src/PlayableBootlib.s`, a read-only wrapper around the
resident bootloader FAT/SD entry points. It checks the original bootloader
signature and requires version 5.0.06 or later. A missing/incompatible loader
fails initialization instead of jumping into absent code. SD transfers retain
F_CPU/8 speed and restore F_CPU/2 for SPI RAM. This changes loading code, not
per-frame SD traffic. Physical SD-card performance has not been measured.
`python tools/build_playable.py --legacy-sd` retains the previous fallback-capable
kernel wrapper for systems without a compatible loader.

Removing the linked standalone SD/FAT fallback saves 1,268 flash bytes: 59,740
becomes 58,472 before portrait playback changes. Looping profile support adds
92 bytes and two SRAM bytes, giving **58,564 flash, 2,876 free, and 3,656 static
SRAM bytes** (440 bytes before stack). Resolution remains 240 pixels wide.

All 42 pre-bout and round-two/three profile resources now contain timed portrait
patches, generated by the original ROM's $BE1A OAM animation routine. The builder
captures 480 NES fields at four-field intervals and returns to the initial image
at field 484. This is a bounded repeating excerpt, not the exact combined period
of every independent portrait motion. Original idle poses determine which parts
move; no artificial movement is added to otherwise static opponent portraits.
Dialogue still displays the deterministic first advice line fully drawn; typing
and the second advice line are not implemented by this change.

The existing entrance decoder now recognizes a loop marker and runs for profile
screens while still accepting Start/Select. Decode staging uses the first 320
bytes of `po_lines`; patch transfer uses its remaining 128 bytes. It no longer
borrows fight-core memory, which must survive corner screens. The live W/L/KO
record row is excluded from animation patches. All frame/patch data remains on
SD and in SPI RAM, with no increase to the 128 KiB resource limit.

`tools/test_profile_animation.py` decompresses and replays all 42 resources,
checks moving pixels, loop restoration and exclusion of the record row.
Its `--emulator` mode checks framebuffer pixels and repeated playback for Joe,
Tiger, Tyson and both Joe corner screens. The scene and entrance emulator suites
cover fight-state preservation, screen routing, music and 1,820-cycle scanout.

Current validation passed: 42 packed loops, five emulator loop/pixel samples,
68 screen routes/rasters, and fourteen entrance pixel/audio/handoff checks. The
screen and entrance runs each retained 188 bytes of untouched stack space. The
cartridge CRC and all 96 embedded fight/scene resource payloads were verified.


## Score panel background correction (2026-10-11)

POINTS digits now use the existing blue-background timer glyphs. Hearts and stars
retain black backgrounds. The smaller digit selector saves six flash bytes, for
58,558 used and 2,882 free; SRAM is unchanged. The HUD test verifies blue glyph
pixels and the live score/timer tile selections, plus 268,800 original ring pixels.


## Knockdown graphics and exhausted Mac (2026-10-11)

The fight atlas lacked most selectors used by opponent state 2, so those requests
left the previous hurt pose on screen. Fourteen new knockdown graphics overlays
provide the original falling/down poses, captured by running $C4E7 and $C890 in
the supplied NES ROM. This follows mid-sequence 8/16-pixel sprite geometry changes.
The exporter covers 54 selectors across the fourteen fights.

PFB1 resource IDs 96..109 hold KD00..KD13; directory byte 6 records their count.
Each 12,800..25,088-byte overlay replaces only the graphics prefix of the current
fight resource. Original table/audio/ring addresses remain intact in SPI RAM.
The renderer switches to the 64-pixel row path for down art. Loading pauses the
fight and briefly blanks the screen; get-up reloads the normal fight resource.
This trades SD transfer time for no additional SPI capacity and little flash.
Physical SD latency remains unmeasured.

Opponent vertical motion now follows the original script during knockdowns,
clipping at the working area's upper edge instead of pinning the sprite in place.
Offscreen source rows are removed before command expansion, preserving the safety
of the overlapping descriptor/scanline-command buffer. Horizontal bounds remain.
The $05 knockdown animation handshake is now 1 on every knockdown; previously
putting the cumulative knockdown count there stalled later fall scripts. Actual
knockdown totals and referee/TKO rules remain in their separate counters.

Mac uses original tired poses 2 and 4 in their 8/15-frame idle rhythm while hearts
are zero. The original NES $14 exhaustion color replaces his normally black
palette entry; green and skin colors remain. Dodging and hurt poses still work,
and restored hearts immediately restore his normal idle and palette. The loop
phase follows fight ticks; the initial four-field pose-88 transition is omitted.

Mac's already-linked nine-stage fall was verified after a natural Kaiser strike,
not just by setting a presentation timer. It is included in both updated cartridge
copies. The full referee event, original get-up scripts and opponent retreat when
Mac falls remain unfinished; this pass does not claim exact knockdown-event parity.

Validation: all fourteen opponent overlays animate and restore fight assets;
Hippo's count-out retains the loss-of-recovery rule. Exhaustion and restored-hearts
presentation pass; all nine Mac falling pose selections appear in live play.
All tested scanlines remain 1,820 cycles. Host checks cover 9,720 descriptor/clipping
cases, original pixels for 23 Mac poses, knockdown timing/handshake rules, and
229,376 frames of packed/native core equivalence.

Current build: 60,230 flash bytes, 1,210 free; 3,659 static SRAM bytes. The maximum
SPI footprint remains 131,072 bytes. Cartridge CRC and all 110 resource payloads
were verified. `knockdown-assets-validation.json` records the emulator results.


## Punch lead-ins and Flamenco palette (2026-10-11)

Normal punches now follow the original hand- and height-specific lead-in poses
through contact, instead of selecting one shared windup per hand. The old right
windup was ROM pose 23, which belongs to the left head punch. Ten additional pose
entries supply the intermediate and first recovery poses. Existing shortened
punch durations remain; full original recovery/contact-dependent sequencing and
the star-punch animation are still incomplete. Lag compensation skips the same
early animation fields as the existing action timer.

Mac descriptor runs now share identical (drawing-row, x-origin) sequences between
poses, with descriptor zero reserved for the transparent offscreen row. Drawing
slots remain 80 clocks and SRAM is unchanged. All 33 poses are pixel-checked
against the ROM; the punch regression compares 260 lead-in samples against
$0B:$8319 across all ten lag-comp settings.

FCEUX captures of both Flamenco bouts show $3F1D/$3F1E changing from the entrance
palette to $26/$30 before play. The legacy gallery baked entrance colors into
upper-body tiles. Playable normal poses now retain the original sprite indices
and use the post-entrance colors; knockdown extraction uses that palette too.
Entrance scenes retain their captured original transitions. The asset regression
checks 347,200 packed pixels, including 5,462 corrected palette pixels.

Current cartridge: 60,954 bytes flash, 486 free; 3,659 static SRAM bytes.

The descriptor sharing saves 2,340 bytes versus separate lists for these 33 poses.
Live emulator checks passed for all four punch types, Mac's exhaustion/fall and
all fourteen opponent knockdown overlays. Scanlines remain 1,820 cycles. Both
cartridge copies match; CRC and all 110 embedded resources pass verification.


## Knockdown continuity and round recovery (2026-10-11)

Opponent counting now clears Mac's punch action and timer, preventing the final
punch from remaining on screen throughout the count. Exhaustion art is limited
to active fighting, and fight-resource loading resets the temporary Mac palette.
Rounds two and three replenish hearts to 20 through the existing gameplay setter.
FCEUX with an exhausted Joe-round fixture confirms normal colors and 20 hearts
when the next round starts. Full original referee/retreat sequences remain pending.

Nine fights preload falling/down art in the normal SPI atlas: Joe, Kaiser,
Flamenco 1/2, Hippo, Tiger, Bull 1/2 and Soda. Header byte 19 marks a resident
knockdown atlas. Their falls and get-ups no longer reload SD or blank the display.
The row exporter widens these atlases to 64 pixels, pads shorter supplemental
rows, and preserves the original fight's vertical anchor. It merges shared
selectors with the original down-art extraction. The remaining Honda 1/2,
Sandman, Macho and Tyson fights retain the SD overlay fallback because their
combined art exceeds the current SPI layout's capacity. This is a partial removal
of the load transition, not a claim that every fight is seamless.

Current build: 61,020 flash bytes, 420 free; 3,660 static SRAM bytes, leaving 436
before stack. SPI usage remains at most 131,072 bytes. Resident down-art pixel
validation covers 266,880 pixels; core packed/native equivalence covers 229,376
frames. See resident-knockdown-validation.json and the live validation reports.

Live verification passed for all fourteen knockdowns and Mac's natural fall.
All nine resident fights performed zero SD reads at the fall and get-up, with
Mac neutral during the count. The exhausted round-break/resume test passed with
20 hearts, pose zero and normal colors. Every checked scanline stayed at 1,820
cycles. Both cartridge copies, their CRC and all 110 resource payloads match.


## Lossless packed fight graphics (2026-10-11)

Every fight now keeps its normal and knockdown poses in SPI RAM. PFA4 stores
two exact RGB332 palette indices per byte, with the sixteen-color palette at
header offsets 48..63. All fourteen atlases use 64-pixel rows. Color indexing
and row overlap packing are lossless; the existing source palette corrections
and clipping policy are retained. All 396 selected poses fit. The largest
complete fight package is Sandman at 88,576 bytes, leaving 42,496 SPI bytes.

The generated packed scanline kernel overlaps 32 SPI reads with palette lookup
and pixel output. It pre-clears next-buffer offsets 48..79 and clears displayed
offsets 80..199 after reading them. Each decoded row still supplies 64 RGB332
pixels to the existing Mac overlay. Uniform eight-pixel floor margins no longer
need flash palette rows. HUD and body lines remain 1,820 clocks, with the same
alternating 5/6-clock body pixels. The gallery renderer remains unchanged.

Six-byte commands combine address bit 16 with the seven-bit X origin. The
linker reserves SRAM 0x100..0x1FF for the expanded fight palette and
0x200..0x58F for 152 commands; ordinary data starts at 0x590. During scenes,
the three palette pages reuse 0x100..0x3FF. The pose decoder uses command
offset 448 for its compressed input. Tests check unread-input overlap and
backward command expansion across every clipping position; the linker checks
these absolute addresses. budget.json includes the 1,168 reserved SRAM bytes
that avr-size's ordinary section totals do not include.

The SD-reload branch at opponent knockdown/get-up is removed. Legacy KD
resources remain in the cartridge directory for host tools, but playable
fights use only the combined PF atlas for these transitions. Initial fight
loads and full scene changes still load SD as before.

Final image: 60,808 flash bytes, 632 free (212 fewer bytes than the prior
61,020-byte image). Static SRAM including reserved buffers is 3,752 bytes,
leaving 344 before stack. Full-roster emulator testing retained 137 untouched
stack bytes; this is measured coverage, not a hardware worst-case proof.

Validation: over 3.5 million pixels matched the previous raw assets; all
fourteen resident knockdown sources and both Flamenco palettes passed their
source checks. All fourteen emulator fights passed 1,820-clock timing, and
every fall/get-up used zero SD reads. Mac's natural fall/exhaustion, neutral
pose during the opponent count, and Hippo staying down passed. The cartridge
copies match and all 110 resource payloads and the program CRC were checked.
No physical-hardware run is claimed.

## Intro residency investigation (2026-10-11)

An experimental layout placed the complete fight at SPI offset 32768 and
streamed captured intro patches through an 8 KiB circular buffer below it.
The prototype eliminated the handoff SD reload, but playback tests exposed
buffer starvation and substantial animation lateness on several opponents.
It is not enabled in the playable build. Sources and the experimental image
are archived in the task workspace under streamed_intro_experiment.
The baseline continues loading a complete intro before playback, then loading
the fight at the handoff; knockdowns and get-ups remain fully resident.

Simply increasing compression is insufficient in the measured worst case.
Sandman's complete fight occupies 88576 bytes, leaving 42496 of 131072 SPI
bytes. A host-side zlib comparison of inline intro patches reached 60560
bytes for the commands alone, excluding framebuffer, palette, and audio.
This is a comparison measurement, not an AVR decoder implementation or a
lower bound on all possible encodings. The small-window candidate was larger.

A better next investigation is a structural intro format: shared sprite/tile
or pose graphics plus time, position, and palette records. Sandman's capture
contains 135 changing frames, 14 distinct opponent selector values, and 50
distinct opponent coordinate pairs. Those counts indicate repeated graphics,
but do not establish a complete memory budget: Mac, referee, crowd, scrolling,
and intro-only graphics also need accounting. Preserve the captured output
losslessly and measure decoder flash and scanline timing before integration.


## TKO celebration, resident effects, and video timing (2026-10-12)

The playable build now holds the ring through the referee's KO/TKO announcement,
Mac's walk forward and victory poses, the crowd cheer, and three bells before
opening the result screen. The Joe third-knockdown reference reaches the result
at field 739 after the knockdown. Mac uses the original background poses 85, 86,
and 87, then holds the final pose. Count-outs use the KO bubble; Hippo still stays
down on his first knockdown. Referee speech is composited into the opponent's
SPI drawing slot below the fallen boxer, shifted left to fit the drawable width.
A catch-up simulation step stops at a scene transition so the following step
cannot erase the TKO result before the screen code consumes it.

All 45 original pulse-channel effects are exported by running the ROM sound
driver offline, including its pulse sweeps. The live game connects hit, block,
miss, dodge, star, falling, count, and bell events and consumes the scripts'
$F0/$F1 requests. Effects temporarily replace their pulse channel while the
music stream continues. Crowd audio is a resampled, four-bit PCM version of the
ROM DMC sample, played at approximately 2 kHz through the mixer's noise slot.
This is a compact audio approximation; the graphics compression remains
lossless. The 96-byte PCM queue covers more than two fields between refills.
No sound effect, cheer, fall, get-up, or celebration reads the SD card.

Audio stream reads run in the main loop. The VSYNC callback only counts pending
fields. A video timing fault in the initial sound integration was caused by
selecting effect sources inside the interrupt-disabled register-copy loop.
That loop could exceed a short VSYNC half-line's remaining time. Sources are
now selected before interrupts are disabled; the linked protected copy takes
93 clocks. The normal noise and PCM mixer paths each take 40 clocks, preserving
the 175-clock HSYNC mixer and 1,820-clock visible scanlines. Linked-code timing
checks cover the publication window and all PCM queue wrap/divider cases.

The common low-SPI block expands to 30,976 bytes: Mac/referee descriptors,
effects at 12,288, referee speech art at 18,000 and 19,536, crowd PCM at 22,000,
and music at 24,576. Only the 46 fields of the victory tune heard before the
result transition are duplicated in the fight package; the result resource
retains the complete song. The largest fight package remains 98,304 bytes at
SPI address 32,768. Every opponent's entrance, complete fight, knockdowns,
effects, and celebration fit in the same 128 KiB SPI device. Sandman uses a
14 KiB history window and has 48 bytes of spare intro storage. The stronger
host-side byte-LZ parser and removal of unused alignment padding preserve all
captured intro pixels and audio.

Flash savings come from a shared bank-script dispatcher, relocating the
remaining constant tables to SPI, and removing unused legacy contact-VM
bookkeeping from the atlas build. The release path retains the legacy VM's
round-lock RAM cleanup. A dedicated 229,376-frame host comparison verifies
every RAM byte and live core/render field against the full legacy cleanup,
normalizing only its unused diagnostic sidecar.

Current budget: 60,604 flash bytes, 836 free; 3,862 static SRAM bytes, 234 before
stack. The full-roster fight and celebration tests retain 92 untouched stack
bytes; the full intro sweep retains 88. The SRAM probe now correctly splits reads crossing the emulator's
4 KiB address wrap; its previous ten-byte reading was a probe artifact.
These are emulator measurements, not a physical-hardware worst-case proof.

The pause at the end of the intro remains: the CPU expands the compressed fight
from SPI while displaying the last entrance frame, then expands the common
block. It is not an SD load. Coarse measured handoff bounds are roughly two to
three-and-a-half seconds, depending on the opponent. The intro regression now
compares every expanded fight/common byte, verifies the restored palette and
ring tile map after 60 fields of play, and checks that the SD read count does
not change. Persistent ring corruption has not been reproduced in these checks;
the short-VSYNC audio publication fault above has been fixed.

Validation reports are in default/playable: tko-validation.json,
effects-emulator-validation.json, audio-emulator-validation.json,
audio-publish-validation.json, entrance-emulator-validation.json,
knockdown-assets-validation.json, ring-validation.json, emulator-validation.json,
resident-intro-validation.json, asset-validation.json, and
contact-cleanup-host-test/validation.json. The package check covers the program
CRC, all 110 resource payloads, and both distribution copies. The current UZE
SHA-256 is e00e1a1386a2ed7a2278df3ef967fe3beba7a610dc8fa9e9e9b339b0d2c3bcf6.


### Between-bout training animation (2026-10-13)

The two championship training resources (22/23) now replay the ROM's $BE1A
OAM animator instead of a single snapshot taken after 90 fields. Each resource
contains 81 patch events and nine distinct character frames, sampled every four
fields, in a repeating 484-field presentation loop. The original training music
and Start-to-next-opponent command remain in place. Each resource is 37,888 bytes
including music and animation and is loaded before rendering; playback needs no
SD reads. Game flash remains 59,944 bytes (1,496 free), static SRAM 3,857 bytes.

The setup now copies the rank/circuit value from $09 into $08 *before* calling
$BA74. The previous exporter did this afterward, so both scenes incorrectly
used the same variant. Minor now uses the daytime setup and major the night
setup selected by the original routine.

This is character animation, not the complete original training sequence:
the skyline scroll, staged text/password presentation, and timed exit still
need implementation. Result cards remain the existing static adaptations; they
cannot use $BE1A directly because their OAM lacks that animator's control list.
Championship, newspaper, dream-match and ending cards remain wired, but their
full NES fades/scroll/text choreography has not been reproduced. Matchup and
corner portraits already use original OAM animation loops.

Validation: test_training_scenes.py independently replays every patch, verifies
bounds, multiple visible frames and an exact return to the initial framebuffer.
Its --emulator option checks both live scenes, a complete loop, animation,
zero SD reads during playback, 1820-cycle visible scanlines and next-matchup
routing. test_playable_scenes.py validates all 82 packaged scene resources,
music, ending continuity and cartridge CRC.


### Common display width and SPI ring prototype (2026-10-13)

Fight scanout now emits 240 pixels at six clocks per pixel, matching presentation
scenes instead of alternating five/six clocks. The HUD's 16-pixel loop has also
been widened to 96 clocks. HUD pixel intervals within each tile remain uneven;
this pass aligns the overall width, not every HUD pixel's subcycle position.
Scene/HUD starts are shifted to the fight position. Scene scanout now uses one
sequential SPI read per frame, retaining its next byte across HSYNC; this supplies
the earlier pixel start without shortening a byte's transfer deadline.

The body kernel moves four clears into eight former mixer-wait clocks, issues
the SPI bank address immediately after the mixer, and completes the final pixel
pair in four former tail-wait clocks. Mixer execution length and all visible
scanline lengths remain unchanged. test_uniform_pixels.py executes the schedule
on 100 randomized rows, verifying pixels, buffer clearing and SPI deadlines.
The live count and scene regressions also verify 1820-clock scanlines.

Linked build: 59958 flash bytes, 1482 free; static SRAM
3857 bytes. No boxer art or gameplay timing was removed.

prototype_spi_ring.py creates lossless ring images and a separately simulated
SPI pixel loop in default/spi-ring-prototype. Legal ring/HUD tile combinations
need 108 RGB triplets. A prepared ring takes 6400 SPI bytes. All fourteen current
fight packages have enough space in their consumed compressed Mac/audio source
block to reuse that region after decompression. The mixed lookup loop uses two
SRAM pages and one flash page, emits six-clock pixels and reads SPI every eighteen
clocks. All 1120 ring rows round-trip exactly through the host simulation.

The SPI ring prototype is NOT integrated into gameplay. Net flash saving has
not been measured. Remaining work includes replacing live HUD tile updates,
packing their source assets without exhausting resident-intro headroom, and
verifying aligned palette storage inside the former tile-map buffer. The
playable build still uses flash ring rows. This pass establishes a feasible
pixel format and inner loop rather than claiming a completed flash reduction.

## SPI ring integrated (2026-10-13)

The playable build now uses the SPI ring renderer described above. All 240 HUD
pixels have an even six-clock period, matching the scene and fight-body width.
The old flash ring rows and tile descriptors are no longer linked.

After common Mac/referee/audio decompression, its consumed compressed source is
reused for a 6,400-byte ring framebuffer and 512 bytes of lossless, two-bit HUD
glyphs. The small shared 108-entry color tables remain in flash; two channels
are copied into aligned SRAM pages for scanout. Their unused inter-page bytes
hold the 25-tile change cache. The old 642-byte tile-map union is now 620 bytes.
Only changing HUD cells are patched. Boundary triplets preserve neighboring
pixels, including the red and gold separators. Live digits, both life bars,
stars, hearts, score, timer, and round number use this path.

Ring resources are included in all fourteen fight/intro packages. Sandman's
resident intro has 161 bytes remaining. The extra resource exposed a 237-byte
in-place expansion overlap; non-windowed decompression now retains one extra
256-byte input block in the existing sector buffer. Windowed intro playback
retains its separate consumer cache. No extra sector-buffer allocation or SD
read is required at the intro handoff.

Final budget: 57,584 flash bytes, 3,856 free (2,374 saved); 3,841 static SRAM
bytes (16 saved), leaving 255 bytes before stack use. The full-roster emulator
run leaves 94 bytes untouched, versus 81 in the previous build.

Validation: 14 resident intros replayed losslessly against 104,567,040 captured
pixels; 14,000 randomized HUD changes preserved all neighboring pixels;
268,800 original ring pixels matched; rounds 2/3, single-digit hearts, bell
freeze/recovery, live HUD pixels, all 14 opponents, and 82 packaged screens/music
passed. The emulator measured all 232 visible lines at 1,820 clocks. Intro
handoffs for Joe, Sandman, and Macho retained exact common/fight data with zero
SD reads. Scene/fight bounds both measured x=10..620 in the emulator capture.

This saves flash without dropping artwork. HUD patching still adds some CPU
work when values change; fixed 60 Hz simulation catch-up remains in place.
The existing intro-to-fight decompression pause remains (Sandman handoff upper
bound 210 fields in the test); this integration does not remove that pause.

Regression commands: test_spi_ring_assets.py, test_spi_ring_live.py,
test_playable_ring.py, test_playable_emulator.py, test_resident_intros.py,
test_bout_intros_emulator.py 0 11 12, test_uniform_width_emulator.py, and
test_playable_scenes.py. The asset lifetime/HUD test also runs during builds.

## First TAS comparison (2026-10-13)

tools/compare_tas_first_bout.py replays 1,800 logical fight ticks using the
supplied assets/tas.fm2 and the matching cached FCEUX RAM capture. It verifies
ROM/movie hashes and the movie-to-trace input phase over 999 frames. Both sides
are aligned at the first active fight flag (NES trace frame 1906); menu, intro,
and loading time are excluded. No later alignment is fitted to hit outcomes.
This first pass runs the host core with playable atlas/roster flags, not the
cycle-exact AVR input path. Lag compensation remains at its default zero.

The supplied movie targets a different ROM checksum and its reference playback
remains on Glass Joe. It is useful as a deterministic input trace on this ROM,
but is not accepted as a synchronized full-game completion benchmark.

Elapsed clock (normalized from the port's countdown) and stars agree throughout
the 1,800 ticks. Current hearts first differ at tick 30: NES 20, port 19.
Joe first loses 5 health at tick 297 in NES versus tick 185 in the host port.
Mac's first damage agrees at tick 985 (11 health); the next hit differs by one
tick (NES 1137, port 1136). The first NES active-fight frames retain script state
$40, while the port has already entered $01. This handoff-state difference
needs investigation rather than another arbitrary input offset.

Default RNG differs immediately. Seeding only the initial frame counter, $19,
and previous buttons delays the first RNG-output mismatch to tick 2. An isolated
host probe removing SyncNamedStateToRam's controller write to $19 makes the RNG
accumulator agree for all 1,800 ticks. RNG output still differs at tick 3, so
this identifies one bug rather than proving RNG/gameplay parity. The probe does
not alter game sources or the shipped cartridge.

Reports and CSVs: build/tas-comparison/comparison.json, default.csv,
rng_aligned.csv, and rng-probe.json. Reproduce the isolated test with
tools/probe_tas_rng_state.py after running the main comparison. Next priorities:
resolve the $19 mirror conflict and the active-fight entry script state, then
check actual AVR input delivery when simulation catches up across display fields.

Full TAS verification (2026-10-14): a fresh supplied-FCEUX runtime played all 66,161 movie controller frames with zero input mismatches, then 1,799 finished-mode frames. It never advanced beyond Glass Joe; screenshots show a rematch/loss and Joe knocking Mac out at the movie end. The later guest-star credits are not a Tyson victory. Results and screenshots are in build/tas-full-verification. A checksum mismatch alone is not proof of incompatibility; this establishes failure in the tested NTSC/old-PPU/RAM-init-0 setup, without isolating ROM revision versus emulator-version/settings causes.


## Automatic larger SPI RAM intro preparation (2026-10-14)

The same cartridge now probes capacity with the kernel's `SpiRamInitGetSize()`
(at startup, before assets are loaded). Two 64 KiB banks retain the previous
128 KiB resident-intro decoder and handoff. Four or more banks put the complete
intro resource and its history ring at 0x20000..0x3FFFF. Before displaying that
intro, the fight is expanded into the original lower-128-KiB layout, followed
by common Mac/referee/audio data and the ring framebuffer. The final handoff
restores SRAM palettes, commands and HUD state without expanding those assets
again. This moves preparation to the initial loading period; it does not hide
SD loading or make initial loading instantaneous. No new SD reads occur during
intro playback or the handoff on either capacity.

The framebuffer reader, intro history reader/writer and music base all select
the upper banks together. Normal screens remain in bank zero. Scanout retains
1820 clocks on all 232 visible lines. The new build uses 58,108 bytes of flash
(3,332 free) and 3,844 bytes of static SRAM. Joe, Sandman and Macho intro tests
pass on both capacities, with at least 94 untouched stack bytes. The former
150/210/180-field handoffs were not observed on the 256 KiB path at the tests'
30-field sampling interval. A separate one-field Sandman trace measured only
two blank/loading fields (about 33 ms), rather than the old 3+ seconds. The
512 KiB configuration also passed Joe's complete intro/fight validation.
`test_bout_intros_emulator.py` detects and verifies
the selected path; configure the emulator for either capacity before running.

The profile exporter also fixes two portrait seams: the right-side text inset
ends before portrait row 40, and the live record row preserves only its left
108 pixels rather than freezing the moving opponent's entire row. All 42
profile loops pass; `test_joe_portrait.py` compares the full Joe portrait with
the ROM renderer at 121 animation samples.


## Original New Game opening (2026-10-14)

Title Start now selects resource 113 before the selected-fight matchup. It
runs the original palette script ($BC1F, command $81), glove poses $0C/$0E/$10/$12
at their two-field timings, then displays "LET'S KEEP IT CLEAN! NOW COME OUT
BOXING!" for the original 96-field hold. Total sequence: 183 fields, 21 visual
changes. PRG bank 8 generates the simultaneous sound stream offline. The
43,008-byte SD asset uses ordinary framebuffer and palette patches; there is
no new resident C interpreter, flash art or permanent SRAM allocation.

`build_opening_scene.py` creates the finite stream and updates the title's
successor; `test_opening_scene.py` verifies decoded pixels, audio, packaging,
and (with `--emulator`) automatic routing for Joe and the first Honda title
bout. Start can skip this scene just like other presentation screens. The
selected fight and lag compensation settings are preserved.

Live opening validation passed at 13 pixel checkpoints each for Joe and Honda 1;
Joe proceeds to profile 39, Honda to title-bout resource 110. Existing 82-screen
packaging/music/CRC validation also passes. Flash remains 58,108 bytes and static
SRAM remains 3,844 bytes. Final package SHA-256: `aed02a0e629e1a03366c3e87f69cb34e790755262188494b3ca50d5f62c96445`.


## BK2 reference and RNG accumulator repair (2026-10-14)

The comparison now reads the replacement McHazard BK2 directly, preserving its
UDLR/Start/Select/B/A log ordering and reset/power commands. The native reference
uses BizHawk 2.3.1 / NesHawk with the supplied PRG0 ROM. Tyson compatibility remains
deferred; this recording has already reached the Super Macho Man TKO screen.

`capture_tas_first_bout.py --emulator <path-to-EmuHawk.exe>` captures read-only RAM
at $A6D4, after the original game update completes, for 4,000 emulator frames.
This avoids mixing partially completed updates into the comparison. The hook
produced 2,960 snapshots with explicit emulator frame IDs. Run
`compare_tas_first_bout.py` next. It verifies controller alignment against $D0
(999 exact samples), then feeds one input per logical update, excluding loading
and without adjusting alignment to force matching outcomes.

The shipped fix removes SyncNamedStateToRam's controller overwrite of $19.
That address belongs to the original RNG accumulator, not an input mirror.
The ROM-based RNG regression now includes frame-end synchronization: it failed
before the fix and passes all 9,728 cases afterward. In the seeded diagnostic
TAS comparison, $19 matches all 1,800 fight ticks; deliberately restoring the
old write fails at tick 1. This is not full RNG parity: $18 is also consumed by
combat scripts, and the scripts still diverge. Default menu/intro RNG phase
is not yet synchronized with NES startup.

The earliest remaining visible differences are the fight-entry script ($40
on NES versus idle $01 in the port), hearts at tick 33, and the first opponent
damage at tick 35. Results are in build/tas-bk2-comparison. Older
build/tas-comparison reports concern the removed FM2 and should not be mixed
with this reference. The video-frame snapshots are preserved separately as
video-frame-ram.bin; ram.bin/frames.txt are the completed-update reference.

This repair saves 12 flash bytes: 58,096 used, 3,344 free. Static SRAM remains
3,844 bytes. Relocated fight tables are byte-identical, so no fight data or
presentation assets were changed by this repair.

The rebuilt cartridge passes all 14 opponents with no fight SD reads, all
visible scanlines at 1820 clocks, and 93 untouched stack bytes. Current package
SHA-256: `878daeb4132feaff4439be319f3fe237574ca21e90f76a06d09429fce096e2a8`.


## In-fight pause menu (2026-10-15)

Select opens BACK / TITLE in the ring HUD during a bout, including knockdown
counts. D-pad directions change selection; A or Start confirms. B or Select
resumes directly. BACK restores the health bars and resumes the saved music
position. Fight updates, RNG, clock, animation and audio stream consumption
stop while paused; returning does not accumulate paused time or turn the
confirmation press into a punch. No SD read is needed to open or close BACK.
The original held-Select recovery during the end-of-round bell is retained.
Presentation-screen navigation remains separate from the in-fight menu.

Menu glyphs share the disposable common-source SPI ring buffer. Its decoded
size grows from 6,912 to 7,168 bytes, still below the consumed common source.
The old debug preview/restart paths and unused opponent-action display mirror
are removed to make space. Normal title fight selection remains available.

Validation is recorded in default/playable/pause-menu-validation.json and
pause-menu-release-validation.json. The menu asset test also exercises random
letter/selection-marker writes beside ordinary HUD glyphs for every opponent.

## Live opponent over crowd, 256 KiB integration (2026-10-27)

The default playable pipeline finishes with build_crowd_playable.py.
`default/PUNCHOUT.UZE` is the cartridge to copy to SD. Its linked ELF, map,
budget and emulator evidence live in `default/crowd-playable/`; the intermediate
128 KiB baseline stays in `default/playable/`. `make -C default playable-crowd`
rebuilds only the integration from that baseline. Use
`python tools/build_playable.py --128k` to produce the earlier renderer for
comparison. The integrated cartridge requires four 64 KiB banks and sets the
emulator cartridge RAM hint accordingly. Reducing this requirement remains
future work.

The fight renderer switches from the ring stream to a double-buffered crowd
strip on lines 48-79. It reuses the opponent's indexed pixel rows, applying
transparency over the original crowd. Per-fight perfect lookup profiles encode
exact RGB triplets, without palette approximation or additional rendered
animation frames. Profiles cover every integer X within the atlas bounds and
every intersecting Y. Pixels retain six clocks and scanlines retain 1,820 clocks.
Opponent rendering above line 48, including the HUD, is not supported.

Banks 0/1 retain the fight atlas, common graphics, music and ring. Bank 2 holds
a 32-entry rendered-strip cache (32 KiB) and temporary row descriptors after
the entrance ends. Bank 3 holds a clean strip and two presentation buffers
(three 4 KiB slots), followed by a per-fight CW resource (7-13.5 KiB). These
allocations fit in the entrance's consumed compressed-fight tail. Fight data
loads directly into banks 0/1 before the movie starts, with no expansion at
handoff. Cache headers are cleared only after playback, without an SD read.

Top palette components share existing storage and the body decode page.
Fixed-cost assembly restores the 36 body codes at the top/body boundary and
restores the top shadow before each frame. HUD glyphs decode/re-encode the
triplet bias. Fades include the shared palette, body colors and shadow. New
state fits in the existing 620-byte union, with no additional static SRAM.

To fit the compositor, PO_StartMatch constant writes are exported as SPI spans,
preserving every byte the original leaves untouched, including RNG state.
Host validation covers 17,920 prior-state cases; independent AVR validation
compares all 1,172 core bytes for all 14 matches. Builds check source hashes
and embedded spans. Moving initialization to data saves roughly 3 KiB of code,
offsetting most of the compositor. Total: 61,024 flash bytes (416 free), 3,778
static SRAM bytes (318 before stack), 256 KiB SPI RAM capacity.

Captured intro movies remain. Native entrances can eventually reuse the atlas
and compositor, reducing movie storage and player code, but that saving is
not claimed here. The UZE is 5,306,880 bytes, 429,056 bytes smaller than the
baseline because obsolete KD resources are replaced by CW resources. This
is SD/package savings; flash increases by 534 bytes from the 60,490-byte base.

Cold forced overlaps currently take approximately 3-7 video fields; cache hits
usually take 1-2. The last complete image remains visible during composition.
This is a known presentation cost, not a 60 Hz guarantee at every upper
position. Simulation catches up using elapsed fields. Reduce cold composition
and cache conflicts before replacing movies with native entrances.

Validation commands (emulator API on private port 19001):

```sh
python tools/test_spi_ring_pixels.py --crowd
python tools/test_crowd_playable_palette.py
python tools/test_crowd_playable.py --exercise 0 1 2 3 4 5 6 7 8 9 10 11 12 13
PUNCHOUT_PROBE_DIR=default/crowd-playable python tools/test_bout_intros_emulator.py
PUNCHOUT_PROBE_DIR=default/crowd-playable python tools/test_pause_menu_emulator.py
```

The crowd test checks all 7,680 RGB pixels per forced strip, including clean
restoration and cache reuse, and checks SD reads, raster timing, clock progress
and stack margin. These are presentation and gameplay smoke tests, not a new
full TAS-parity claim.
The integrated cartridge passes all 14 gameplay smoke fixtures and all 14
entrance/handoff checks, with zero SD reads during fight updates or handoffs.
The 98 forced crowd cases compare 752,640 RGB pixels exactly. All 232 active
scanlines retain 1,820 clocks; minimum measured gameplay stack gap is 160 bytes.
Pause/resume and the original eight-field fade cadence also pass. All 14 CW
resources regenerate byte for byte. See default/crowd-playable/release-validation.json.
Cartridge SHA-256: b8f7c136090de13947e6a213c064f47b637a5ba11ead2b3d651ab5352d294d57.
## Crowd composition optimization (2026-10-27)

Cold composition now reads ready-to-use four-byte row records instead of
inflating three descriptor planes and scanning every transparent pixel. Each
record contains the resident pixel address, trimmed X and byte length/bank.
The builder places records in unused PF space or the consumed intro-fight
tail, with per-pose pointers in the CW header. No new pixel atlas is stored.
The original CW size at header offset 36 makes incremental placement repeatable.
The build checks every visible pixel in all 59,952 source atlas rows.

Removing the descriptor workspace permits a 64-entry strip cache in the whole
of bank 2 after the intro, twice the previous capacity. Cold rows are written
to the hidden presentation buffer as they enter the cache, avoiding a second
SPI read/copy pass. Warm presentation resumes at the next unfinished row after
an IRQ. Epoch-safe assembly transfers preserve only the necessary registers,
using the kernel's documented transfer clobbers. Palette zero is installed
before the first live field. An unchanged-palette composition that has already
crossed a field no longer waits an additional field before publication.

Flash is 60,952 bytes (488 free), 72 bytes smaller than the previous release.
Internal SRAM remains 3,778 bytes; SPI capacity remains 256 KiB. The additional
precomputed metadata increases the cartridge by 180 KiB to 5,491,200 bytes.
This is data loaded before the entrance; there is no additional SD read at
fight handoff or during composition. Captured movies remain unchanged.

The entrance fixture now observes completed patches at po_intro_patch_done,
a zero-byte breakpoint marker, instead of relying on a brief polling window
between patches in movies running behind their audio clock. Memory probes
respect the API's 256-byte read cap, including larger core snapshots.
The paired 98-case emulator sweep compares 752,640 RGB pixels exactly. Mean
cold-update cost (42 designated cases) falls from 4.476 to 2.714 video fields,
a 39.4% reduction. The peak falls from seven fields to five. Mean repeated-cache
cost falls from 1.571 to 1.071 fields. These are end-to-end presentation costs,
including body preparation, and individual results depend on raster phase.

All 14 gameplay smoke tests, all 14 zero-SD entrance handoffs, 28 committed
entrance frame checkpoints, pause/resume and the eight-field fades pass.
All 232 active scanlines retain 1,820 clocks; minimum measured stack gap is
160 bytes. Full AVR initializer validation also passes all 1,172 core bytes
for every match with the corrected memory-probe chunking.
See default/crowd-playable/optimization-validation.json and release-validation.json.
Cartridge SHA-256: 862c77fd6fa6fb55eceae39221f57d4723073266f4e4f2dab4c752f682d0389b.