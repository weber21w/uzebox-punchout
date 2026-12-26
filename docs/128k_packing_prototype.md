# Lossless 128 KiB SPI packing prototype

This is an offline experiment, not a playable firmware change. The released
`default/PUNCHOUT.UZE` remains unchanged. Generated images and reports live in
`default/128k-packing-prototype/`; these `.bin` files are experimental memory
images, not cartridges that can be run in the emulator.

## Result

All fourteen matchups fit in 131,072 bytes in both proposed memory phases.
Sandman remains the largest:

| Phase | Occupied, including alignment | Free |
|---|---:|---:|
| Fight | 114,968 | 16,104 |
| Native intro with fight data resident | 130,088 | 984 |

The intro allocation includes the expanded common graphics/audio block, expanded
ring, complete compressed fighter/scripts, crowd profiles, virtual-read cache,
and space for the first decoded opponent pose. Those allocations retain their
addresses across the transition. Intro-only storage can become the second pose
buffer, crowd presentation buffers, and rendered crowd cache after playback.
This removes the *storage requirement* for a full fight expansion at handoff;
it does not establish a stall-free or fast enough AVR implementation.

## Packing

The original PF prefix, through the start of the compressed ring resource,
contains the fighter pixels, compressed pose descriptors, scripts, mappings and
profile data. Preserve it as a virtual address space in independently compressed
256-byte blocks. Each block has an eight-byte directory entry and uses the
existing byte-LZ format, falling back to literal bytes when smaller. LZ history
never crosses a block, so a read needs at most a 256-byte decoded block.

Sandman's prefix falls from 85,516 to 42,909 bytes, including its directory.
Eight decoded blocks and their tags occupy 2,080 SPI bytes. Main-thread code
would translate original virtual addresses through this reader.

The video interrupt must not decompress these blocks. Two expanded 64-pixel-wide
opponent poses are reserved for direct raster reads. Sandman's height is 140,
so each buffer requires 4,480 bytes. Row origins have a separate allocation.
Preparing the next pose must populate the inactive buffer and publish its row
commands atomically. Current gameplay table accesses also need virtual reads.

The 64-entry rendered crowd cache becomes eight entries (8,192 bytes). Exact
crowd profiles, profile-selection data, initializer spans and packed background
are retained. The extra expanded crowd row tables are removed: the original
compressed PF descriptors contain the same addresses and row origins. Crowd
front/back buffers use 2,624 bytes each rather than padded 4 KiB slots. The clean
strip comes from the existing ring map, avoiding a third presentation buffer.

## Intro phase

The alternative intro image contains the existing host-native PNI patterns,
lookup, state deltas, timing and audio, plus its framebuffer, palette, state
buffer, history and row-command allocations. It does not retain the legacy
intro movie. Small intro regions use 16-byte alignment, and decoder history
retains 256-byte alignment. All persistent fight regions remain at the same
physical offsets as the fight-phase image.

Archived PNI audio predates later reference capture fixes. The experiment
refreshes that section from the current NES capture and updates its header;
it does not modify the archived PNI resources or the playable cartridge.

## Validation and limits

The builder reconstructs the entire virtual PF byte for byte and checks all
59,952 opponent rows across 461 poses. It compares pixels and row origins and
checks source bytes after serializing the physical images. This preserves all
stored poses, including knockdowns and get-ups.

All fourteen independent intro tests passed: 1,920 frames / 106,905,600 RGB
pixel bytes, with exact current reference audio. The test reads the actual phase image, replays NES state
deltas and its tile dictionary, compares rendered RGB frames with the current
captured reference, and verifies current intro audio bytes. Sandman's 143 frames
contain 7,962,240 exact RGB pixel bytes. This is host replay, not AVR scanout.

Runtime performance is the main remaining uncertainty. With an initially empty
eight-block cache, Sandman's poses need up to 31 block decodes; the maximum
across the roster is 42. That can mean decoding up to 10,752 bytes for one pose
before accounting for crowd composition. These counts are not cycle timings.
The existing native intro renderer is also not integrated or proven fast enough.

No AVR flash budget has been established for this design. The release baseline
used here had 488 bytes free (the later runtime-training release has 2 bytes),
so integration must replace obsolete movie/descriptor paths
and measure the resulting linked size. The prototype proves a lossless storage
layout, not that the complete implementation meets CPU, SRAM, flash or transition
timing requirements. Sandman's intro margin is only 984 bytes; additional SPI
scratch must be budgeted explicitly.

Reproduce from the project root:

```text
python -B tools/prototype_128k_fight.py
python -B tools/test_128k_packing.py
```

The next useful implementation experiment is an isolated AVR virtual-block
reader and inactive-pose decoder, timed against the current renderer, before
replacing the released intro or fight paths.

## AVR timing experiment (2026-10-27)

`tools/build_packing_benchmark.py` builds a diagnostic with the release
video/audio kernel. It keeps the complete gameplay core's storage, but does not
execute gameplay or scenes. Its linked size is not a full-game flash budget.
The 232-line blank raster consumes the normal visible-line time and invalidates
all 448 scratch bytes once per field, exercising epoch-based decoder retries.
Ordinary lines measure 1,820 clocks; the pre-existing blank raster's final
end-of-field branch measures 1,823 clocks. The release renderer is unchanged.

Sandman poses 0, 18 and 35 were measured with interrupts disabled for CPU cost,
and with the timed video interrupt enabled for elapsed fields. Every trial's
output was compared with the original atlas; the original assembly descriptor
decoder was checked against its original row records as a baseline.

| Method | CPU clocks, sampled cold poses | Fields with video running |
|---|---:|---:|
| Original descriptor decoder, without copying pixels | 13,128–13,726 | Not a complete render measurement |
| New 8-block reader, expanding a complete pose | 842,358–937,659 | 22–26 |
| Direct scanout from a 96-block decoded cache, cold | 451,752–569,517 | 13–16 |
| Direct cache, rebuilding an already resident pose | 123,942–155,422 | 4–5 |

The larger-cache timing experiment avoids full pose copies. Original compressed
descriptors decode through the existing assembly routine. Rows reference decoded
cache pages directly; only rows crossing a page boundary are copied to a small
patch area. Cache tags and the virtual-page-to-slot map are in SPI RAM.
All compressed-trial source/cache/patch accesses fit below 128 KiB; a separate
raw oracle above that boundary is used only by the baseline trial. This alternate
96-block cache has **not** been integrated into the complete phase layouts, and
the benchmark does not exercise eviction while an old pose is being scanned.
Full integration would require pinning active/new pose pages and budgeting the
slot map, tags, patch directories and command staging. Repeated-pose timings
include rebuilding the row list; a future prepared-command cache could skip it.

The sampled outputs are exact, but both C implementations are too slow for
integration. Cold block decoding and many small SPI transactions dominate.
Profiles of resident-pose rebuilds show SPI read/write loops, transaction address
setup and function call save/restore overhead among the hottest instructions.
The initial complete-pose implementation also spends about 455,000–458,000 CPU
clocks copying and staging an uncompressed pose, so improving LZ alone cannot
make that design competitive.

The diagnostic retained at least 246 untouched stack-gap bytes. This is a
diagnostic measurement, not evidence that additional state fits the complete
game. Results, profiles, ELF and test ROM are under
`default/128k-avr-benchmark/`; `summary.json` records artifact hashes. The release
cartridge hash remains
`862c77fd6fa6fb55eceae39221f57d4723073266f4e4f2dab4c752f682d0389b`.

Reproduce with the private emulator API on port 19001:

```text
python -B tools/build_packing_benchmark.py
python -B tools/test_packing_benchmark.py 11 --poses 0 18 35
python -B tools/test_packing_benchmark.py 11 --cached --profile --poses 0 18 35
```

The next step is to reduce block-decoder cost and batch/cache metadata accesses,
then measure real pose transitions and safe cache eviction. The 128 KiB storage
proof remains promising; its first runtime implementation is not ready to ship.

## Assembly decoder and batched metadata (2026-10-27)

The diagnostic now uses `src/PackingDecode.s`. `PB_Unpack` expands independently
compressed blocks into the existing 256-byte output scratch; its input uses
the remaining 192 bytes. Larger compressed blocks retain the C fallback, and
literal blocks copy directly. No compression format or source artwork changes.
The 218-byte assembly routine validates input/output bounds and match distances,
preserves the AVR ABI, and lets the caller retry if video invalidates scratch.

The cached path also uses a 32-byte window for page-map misses, reads the full
page map for resident poses, and remaps row pointers through the 168-byte
`PB_MapRows` assembly routine. It validates both source pages for boundary rows
before publishing pointers. Cross-page patches read their two physical pages
directly. Each boundary row gets a patch slot, removing the previous quadratic
SPI directory search. The roster's maximum is 25 boundary rows, below the
diagnostic's 32-slot limit. A field interrupt can still require a scratch retry;
the complete active-renderer publication/pinning protocol is not implemented.

Paired measurements use the same Sandman poses 0, 18 and 35:

| Measurement | Previous C diagnostic | Optimized diagnostic |
|---|---:|---:|
| Mean cold CPU clocks | 527,584 | 374,147 (29.1% reduction) |
| Mean resident CPU clocks | 142,739 | 64,791 (54.6% reduction) |
| Cold elapsed fields | 13–16 | 9–11 |
| Resident elapsed fields | 4–5 | 2–3 |

All outputs match the original pixels and row origins. The full linked-assembly
test covers 2,984 eligible source blocks, all 461 pose maps, 461 missing-page
cases, and 3,132 instruction-level IRQ injections, including epoch rollover.
Input/output guards, Mac's executable command fields, zero register and callee
saved registers are checked. The remaining 346 literal and 183 larger compressed
blocks use the direct-copy/fallback paths rather than this assembly routine.

An emulator sequence visits all 36 Sandman poses and returns to pose 0 without
clearing the cache. All 5,180 reconstructed rows match, including after FIFO
eviction. It takes 3–12 fields per transition (mean 7.86); this is synthetic pose
order, **not a gameplay trace**. It verifies prepared output after eviction, not
that an active scanned pose remains pinned during preparation. Cold misses are
still too costly to integrate. Prefetching/prepared-command reuse and safe
active-pose cache ownership remain necessary runtime work.

The diagnostic is 30,458 flash bytes and 3,696 static SRAM bytes; neither is a
full-game budget. Its stack-gap test retained 255 bytes in the sequence test.
Source changes add four diagnostic state bytes, reusing existing transfer and
scratch buffers. The released cartridge remains unchanged.

`assembly-optimization-summary.json` contains paired metrics and the current
ELF hash. `assembly-before/` preserves the old diagnostic ELF and measurements.
Reproduce after building the diagnostic:

```text
python -B tools/test_packing_decode_assembly.py
python -B tools/test_packing_benchmark.py 11 --cached --profile --poses 0 18 35
python -B tools/test_packing_benchmark.py 11 --sequence
python -B tools/summarize_packing_assembly.py
```

## Prepared-pose reuse and idle prefetch (2026-10-27)

`src/packing_prefetch.inc` now builds a pose in SPI RAM without writing the
active opponent or Mac command fields. Four prepared records each contain a
32-byte header, row commands, pin bitmap and up to 32 boundary patches. The
format uses the existing source descriptors and pixels without artwork loss.

Descriptor expansion and pixel-row resolution run as resumable service steps.
A service request handles up to eight small steps and stops on a cache miss.
Active and in-progress poses pin their decoded pixel pages. FIFO replacement
skips both pin sets. Evictions invalidate unprotected prepared records through a
generation counter; rollover explicitly invalidates old records so stale page
pointers cannot become valid again. A ready pose retains its pins until commit.
Commit copies only the three opponent bytes per row and transfers ownership of
the pin set. A repeated commit is rejected, preserving active ownership.

The concrete fight-phase layout is generated by
`tools/build_prefetch_layout.py` under `default/128k-prefetch-prototype/`:

| Region | Bytes |
|---|---:|
| Immutable fighter/common/ring/crowd resources | Original positions, end <= 90,112 |
| Four prepared pose records | 6,144 |
| 96 decoded pages | 24,576 |
| Virtual-page map and slot tags | 704 |
| Crowd front/back buffers | 5,248 |
| Two rendered crowd cache entries | 2,048 |
| Free tail | 2,240 |

All fourteen complete **fight-phase** images fit within 131,072 bytes. The live
renderer and native intro phase have not been integrated with this layout. The
crowd cache is reduced to two entries; its impact on live crowd composition has
not yet been measured. These files remain experimental SPI images, not playable
cartridges.

The private-emulator test covers Sandman, Super Macho Man and Glass Joe:

- 21 committed poses reproduce every original indexed pixel and row origin.
- Six prepared-record hits need zero decode service calls and zero block misses.
- During background work, write watchpoints enforce that all active command
  bytes remain untouched. Active pixel pages and the active prepared record are
  also compared with snapshots.
- Cache-pressure sweeps touch every virtual page, in eight-page batches. They
  preserve both the active pose and a completed prefetch waiting for display.
- Each fighter forces generation rollover twice, rejects stale prepared records,
  and rejects a duplicate commit without dropping active page protection.
- The diagnostic retains at least 203 untouched stack-gap bytes.

Cold preparation takes 17–34 service calls. With one opportunity per idle field,
the unstressed samples complete in 19–37 VSYNC intervals. Once ready, the command
copy takes roughly 14,535–19,868 clocks without the visible-raster interrupt
(about 0.51–0.69 ms at 28.636 MHz). With interrupt interference, sampled handoffs
span up to 445,772 wall clocks, under one nominal field. This eliminates decoding
from a **prepared** pose handoff, not the need to prepare an uncached pose.
Individual service requests can still cross two VSYNC intervals, so foreground
simulation scheduling and tighter work budgeting remain integration work.

Timing correction: earlier tables used the emulator's frame counter, which also
counts partial frames returned at debug stops. The newer measurements use the
kernel's `vsync_counter` and separately retain emulator frame counts and wall
cycles. Earlier CPU-cycle reductions remain valid; the old frame-count tables
must not be treated as exact hardware VSYNC counts.

The source block decoder and row mapper again pass all 2,984 eligible blocks,
461 pose maps, missing-page cases and 3,132 injected interrupts on the current
linked ELF. The diagnostic currently occupies 32,784 flash bytes and 3,745 static
SRAM bytes; these remain **diagnostic**, not full-game integration budgets.
`prefetch-summary.json` records current hashes and scope. The playable UZE is
unchanged. Next work is script-driven scheduling, real scanout publication,
crowd-cache performance, intro overlap and a complete linked flash/SRAM budget.

```text
python -B tools/build_prefetch_layout.py
python -B tools/build_packing_benchmark.py
python -B tools/test_packing_decode_assembly.py
python -B tools/test_packing_prefetch.py 11 12 0
python -B tools/summarize_packing_prefetch.py
```

## SPI and handoff assembly pass (2026-10-27)

The diagnostic now uses assembly adapters for 24-bit buffered SPI transfers,
register-valued byte transfers, opponent-row scatter, and pin ownership transfer.
The read adapter removes the old C bank-splitting/prologue loop: the SPI device
carries its sequential address across the 64 KiB boundary. Zero-length reads
remain no-ops, and transfers retain epoch-based retry protection. Byte adapters
avoid SRAM temporaries and counted-buffer overhead for descriptor deltas and
single-byte cache metadata. Scatter writes only opponent command fields.

Paired CPU-only tests run the preserved old and new cartridges with interrupts
disabled, identical source data and identical service-call/miss counts:

| Fighter | Total prefetch CPU clocks before | After |
|---|---:|---:|
| Sandman | 699,794 | 618,710 |
| Super Macho Man | 795,326 | 710,089 |
| Glass Joe | 560,019 | 500,366 |

Combined CPU work decreases 11.0%. The command handoff alone decreases 22.4%,
to 9,675–13,128 foreground CPU clocks in those samples. These exclude raster
interrupt cost and idle scheduling; they are not full-game frame-rate gains.
The diagnostic shrinks from 32,784 to 32,774 flash bytes, including the added
transfer-test hook, with static SRAM unchanged at 3,745 bytes. The SPI layout is
unchanged and still leaves 2,240 tail bytes. Full-game integration is unchanged.

Validation includes 14 emulator SPI reads across the bank boundary and at zero
length; 1,628 scatter bounds/Mac-field cases; 64 pin-transfer cases; 30 transfer
ABI cases; and 528 byte-transfer ABI/retry cases with simulated transactions.
Existing source-block/pose-map/IRQ tests pass on the new ELF. The emulator again
passes all 21 pose commits, cache pressure, active/pending protection, generation
rollover and duplicate-commit checks across the three fighters. The measured
diagnostic stack gap is at least 198 bytes.

`prefetch-before/` retains the prior ELF, cartridge and measurements.
`prefetch-cpu-comparison.json` and `transfer-assembly-summary.json` record the
paired results and current hashes. The normal playable cartridge remains
unchanged.

```text
python -B tools/test_packing_transfers.py
python -B tools/test_packing_decode_assembly.py
python -B tools/profile_packing_work.py
python -B tools/test_packing_prefetch.py 11 12 0
python -B tools/summarize_packing_transfer_assembly.py
```

## Batched descriptor back-references (2026-10-27)

Descriptor expansion now sends an overlapping copy run to `PB_PlaneMatch` rather
than updating C state and calling byte helpers separately for every delta. It
retains the same sixteen-delta step budget and byte-exact three-column layout.
Literal bytes keep the existing path. The 86-byte routine holds its SPI cursors
in registers, preserves the kernel byte-helper clobber contract, retries an
interrupted transaction, and advances 24-bit cursors by three. Each source read
follows the previous completed write, preserving overlapping distance-one runs.

Paired CPU-only measurements against the immediately preceding diagnostic:

| Fighter | Total prefetch clocks before | After |
|---|---:|---:|
| Sandman | 618,710 | 580,137 |
| Super Macho Man | 710,089 | 673,954 |
| Glass Joe | 500,366 | 475,210 |

Combined prefetch CPU work decreases another 5.46%. Miss counts and service-call
counts are unchanged. Diagnostic flash increases by 34 bytes to 32,808; static
SRAM remains 3,745 bytes and the SPI layout still has 2,240 tail bytes free.
Batching literal runs too was tested, but required substantially more flash for
little additional speed, so only the smaller back-reference change is retained.

The linked run-copy tests cover 384 cases: counts zero through 32, distances
one through 255, 64 KiB bank carry and overlap. All 3,086 instruction-position
interrupt injections pass with modeled corrupt-on-interrupt SPI transactions,
including epoch rollover, memory guards and ABI checks. The general decoder,
row-map, scatter, transfer and pin tests also pass. The real emulator again
passes 21 exact commits and both active/pending eviction protection across the
three fighters; its diagnostic stack gap remains at least 199 bytes.

`prefetch-run-before/` preserves the prior cartridge, ELF and measurements.
`run-cpu-comparison.json`, `plane-match-validation.json` and
`plane-match-summary.json` record results and hashes. `pose_avr_test_cpu.run`
accepts optional hardware-call hooks for the SPI model; normal instruction
tests use the unchanged non-hook execution path. The released playable build
remains unchanged, and the full-game budget and renderer integration remain open.

```text
python -B tools/test_plane_match_assembly.py
python -B tools/test_packing_decode_assembly.py
python -B tools/profile_packing_work.py --baseline prefetch-run-before --output run-cpu-comparison.json
python -B tools/test_packing_prefetch.py 11 12 0
python -B tools/summarize_plane_match.py
```

## Shared cache ownership assembly (2026-10-27)

The prototype now calls assembly `pb_pin` and `pb_pinned`, sharing an eight-byte
flash mask table instead of repeating C variable-width shifts. These operate
only on foreground-owned active/build bitmaps; raster interrupts do not modify
those bitmaps. No additional SRAM or SPI storage is needed.

Against the immediately preceding diagnostic, flash falls from 32,808 to
32,784 bytes (24 saved), with static SRAM unchanged at 3,745 bytes. Cold-pose
foreground CPU work increases slightly because the shared functions introduce
call overhead: Sandman 580,137 to 581,036 clocks; Super Macho Man 673,954 to
675,119; Glass Joe 475,210 to 475,968. Miss counts, service counts and commit CPU
cost are unchanged. This is a small flash saving, not a speed improvement.

The linked instruction tests cover 2,304 ownership cases over all 96 slots,
including all four active/pending ownership combinations, and 4,320 interrupt
injections. They check exact mask results, memory guards, callee-saved registers
and the AVR zero register. General decoder and descriptor-run tests also pass.
The emulator pixel/eviction results and stack gap are recorded with the current
ELF hash in `pin-assembly-summary.json` after all three fighters complete.

`prefetch-pin-before/` preserves the prior diagnostic ELF, cartridge, symbols,
budget and C implementation. The playable release remains unchanged. These
diagnostic sizes do not establish the integrated game's final flash budget.

```text
python -B tools/test_packing_pin_assembly.py
python -B tools/test_packing_decode_assembly.py
python -B tools/test_plane_match_assembly.py
python -B tools/profile_packing_work.py --baseline prefetch-pin-before --output pin-cpu-comparison.json
python -B tools/test_packing_prefetch.py 11 12 0
python -B tools/summarize_packing_pins.py
```

## Current round-return assets and two-bank scanout

The round-buffer probe reads the 28 DBR4 movies from the published cartridge.
It crops the solid scanline margins while reserving full-width rows for the
live HUD. Each remaining row carries a three-byte header immediately before
its pixels. This lets the AVR scan the row headers and pixels with a single
SPI read across the field, without keeping per-line commands in SRAM. The
framebuffers remain double buffered. The original compressed patch stream,
audio bytes and five-byte handoff clock are copied into the probe assets.

Host replay checked all 3,322 committed frames and their palette writes.
It applies each original patch to the cropped back buffer, checks that every
discarded pixel is a solid margin, and compares every reconstructed index,
palette entry and commit timestamp with the shipping movie. The existing
round-return regression also passed all 28 movies against the NES captures.

The two-bank CUEX diagnostic compares three fixed frames from each movie
with uncropped scanout. All 84 frames matched at 1,820 clocks per
scanline. Its padded `PORASTER.UZE` uses `packrom dependency=`
and reads the first fixture from that file. Subsequent fixtures are injected
with the emulator API. The test measures the raster and compares complete
screenshots. It does not run the movie decoder or enter a fight.

| Measurement | Result |
| --- | ---: |
| Framebuffer savings, including the new row headers | 11,374–13,230 bytes |
| Movie savings, including the row table and decoder history | 10,939–12,502 bytes |
| Sandman round-two crop plus compressed fight and crowd | 161,517 bytes |
| Sandman round-two shortfall before fight expansion | 30,445 bytes |

The native-state probe reconstructs Sandman's and Tyson's later-round movies from
lossless NES video-state deltas and a tile dictionary. The decoded states,
rendered pixels, original capture times and handoff clock agree with the
original captures. Counting the two cropped buffers, compressed fight and
crowd data, audio and decoder history gives dense estimates of 105,791 bytes
for Sandman round two, 105,400 for Sandman round three and 100,131 for each
Tyson return. Sandman's estimates leave about 25 KiB for placement and
expansion work. They omit compositor scratch and do not measure whether the AVR can generate each frame by its original deadline.

The shipping cartridge still requires 256 KiB. The remaining work is to
compose the native state into the cropped back buffer on the AVR and to
prepare the final fight and crowd working set before the original handoff.
The existing compressed-fight prototype needs faster cold pose preparation
before it can replace the shipping renderer.

Reproduce from the project root:

```sh
python3 -B tools/probe_128k_round_buffers.py --out build/128k-current/cropped
python3 -B tools/probe_128k_round_scanout.py --assets build/128k-current/cropped \
  --out build/128k-current/scanout --matches 0 1 2 3 4 5 6 7 8 9 10 11 12 13
python3 -B tools/probe_128k_native_returns.py \
  --movie-report build/128k-current/cropped/report.json \
  --report build/128k-current/native-report.json --matches 11 13
```

## Timed cropped playback

The next probe translates each captured patch to its destination in the cropped
back buffer during packaging. The AVR then uses the shipping byte-LZ inflater,
audio service and buffer swap. A cached patch transfers directly from the
scene cache when it fits in a single page. Patches that cross a page use the
existing refill and retry logic. The probe loads its movie from a single
padded `PORASTER.UZE` with `packrom dependency=`.

The first timed pass exposed 22 late commits across King Hippo and Super
Macho Man. With direct cache transfers and a 16 KiB history for King Hippo,
the revised diagnostic hit all 3,294 commit deadlines across the 28 movies.
All 28 end markers arrived on their original fields, and three checkpoints
per movie matched the expected cropped framebuffer and palette. The test
also checked selected raster latches against the committed buffer and field.
The end marker stops before loading or resuming the fight.

A separate host probe copies exact 8-by-4 blocks from the visible framebuffer
when a match exists and supplies literals otherwise. The six tested movies
for Glass Joe, Sandman and Tyson replay byte for byte at the original
timestamps. This saves another 9,317–13,030 bytes relative to the first
cropped-movie layout, but Sandman's denser round-three estimate still exceeds
128 KiB by 18,990 bytes before fight expansion. The copy path has not been
timed on AVR, and the estimate assumes cropped buffers for both ends.

The remaining release blocker is placing the fight, crowd and movie data in
the same two banks and proving fight preparation before the handoff. The
timed diagnostic holds one movie and ends at its handoff marker. The
published game retains its 256 KiB layout.

Reproduce a dense-tail case and the motion-copy measurements:

```sh
python3 -B tools/probe_128k_timed_returns.py --assets build/128k-current/cropped \
  --out build/128k-current/timed-hippo --match 4 --round 3 --history-bits 14
python3 -B tools/probe_128k_motion_returns.py \
  --movie-report build/128k-current/cropped/report.json \
  --report build/128k-current/motion-report.json
```

## Preparing fight graphics during the return

The two-bank handoff diagnostic carries the return movie and a block-compressed
copy of the shipping ring, the opponent pose selected at the captured handoff,
and two clean crowd presentation buffers. It loads both from the dependency
payload of one padded cartridge before starting the movie.

During playback, the AVR prepares one block at a time in movie input space
that the inflater has already read. It gives the movie's next frame and
inflater lookahead priority. The prep decoder uses a separate 256-byte area
of AVR SRAM so it preserves the movie inflater's previous output page for
back-references. Before the handoff, the diagnostic compares the prepared
SPI RAM against the original graphics bytes.

Across all 28 round returns, 3,294 commits and all 28 end markers hit their
original fields. Every committed cropped framebuffer and palette matched
the shipping movie, and 69 sampled raster latches selected the expected
buffer on the commit field. Each return prepared 15,947–17,234 exact graphics
bytes and finished 158–366 fields before its handoff marker. Per-return
results are in `build/128k-current/overlap-exact/report.json`.

Appending the existing complete compressed fight region would exceed the
current layout in 18 of the 28 returns. Sandman round two has 12,800 bytes
free below inflater history and a 42,909-byte compressed fight region.
Keeping that region as a separate resident copy would exceed the two-bank
budget by 30,109 bytes in that case.

The end marker still stops the diagnostic. The prepared pose, ring and crowd
buffers do not include the complete opponent pose and script data, and the
diagnostic does not switch to the fight renderer or resume gameplay.

```sh
python3 -B tools/probe_128k_handoff_prep.py --assets build/128k-current/cropped \
  --out build/128k-current/overlap-sandman-exact --match 11 --round 3 \
  --verify-all-frames
```

## Streaming the compressed fight during the return

`probe_128k_handoff_stream.py` packs the opponent graphics, pose descriptors,
scripts and mappings directly from the current shipping cartridge. The host
decodes the resulting block directory and compares it byte for byte against
the original fight prefix before packaging.

The diagnostic reads the packed fight from the same padded cartridge during
the return. It places sectors first in free space below the movie history,
then in consumed graphics preparation input, then in retired movie input.
It starts after the active raster and gives a FAT cluster advance its own
slot when it would require an extra SD read. Each transfer preserves both
movie cache pages and the emulator verifies every completed sector against
the packed source.

All 28 returns staged their fight prefix 86–465 fields before the original
handoff marker. All 3,294 committed framebuffers and palettes matched the
shipping movies, and all 28 handoff markers arrived on time. The current
Sandman fight prefix is 53,064 packed bytes. Its round-two diagnostic also
passed CUEX's slow SD preset. Per-return results are in
`build/128k-current/stream-exact/report.json`.

The diagnostic still ends at the marker. It does not install the virtual
fight reader in gameplay or stage the common assets and crowd profiles.
Sandman round two has 21,863 bytes left in the aggregate fight-phase budget
after counting the staged data, prepared graphics, expanded common assets
and compact crowd data. That figure excludes address placement, caches and
any entrance data still live during the switch. SD timing in this test is
from the emulator.

```sh
python3 -B tools/probe_128k_handoff_stream.py --assets build/128k-current/cropped \
  --out build/128k-current/stream-sandman --match 11 --round 2 \
  --verify-all-frames
```

## Staging common assets and crowd profiles

The stream now also carries the shipping common graphics and audio in
their original byte-LZ format, plus the crowd profiles and initializer
data in independent blocks. The compact crowd resource ends where the
expanded pose row tables begin. Those tables duplicate data in the
fight prefix, whose original descriptors remain available.

The part of the stream that fits above the movie is read with the scene
before its clock starts. The rest uses the existing blanking-time loader.
Sandman requires 66,499 packed bytes, or 66,560 bytes including sector
padding, plus 17,036 bytes of prepared ring, pose and crowd graphics.
The packed bytes and prepared graphics are read back from SPI RAM at the
handoff marker. All 28 returns finished staging 7–321 fields ahead of
their markers, with all 3,294 committed framebuffers and palettes exact.
Sandman round three also finished 10 fields early under the emulator's
slow SD preset. Per-return results are in
`build/128k-current/all-assets-exact/report.json`.

Common and crowd data still need a runtime decode or read path, and
gameplay must consume the split fight resource. The diagnostic verifies
the timed entrance and resident bytes through the handoff marker.

## Sandman round-two expansion timing

The expansion probe retires the movie, moves the prepared ring to the
former inflater history, expands the common block at its normal origin,
and expands the crowd profile data below the ring. It checks the expanded
data and reads back the packed fight and prepared pose and crowd buffers
to catch overlaps. All verified spans total 122,521 bytes, leaving 8,551
bytes before allocations for the fight renderer and its caches.

The entrance still reaches the original field 469. Expanding the fight
layout after that marker takes six fields in the emulator. This measures
the cost of the current layout and decoder. The probe ends before the
first fight frame and does not establish a playable handoff.

```sh
python3 -B tools/probe_128k_handoff_stream.py --assets build/128k-current/cropped \
  --out build/128k-current/sandman-fight-final --match 11 --round 2 \
  --verify-all-frames --measure-expansion
```

The opening-pose probe stages the idle Mac row commands with the ring and
opponent. It relocates executable row addresses against the diagnostic
link and runs the shipping Mac command publisher at field 469. All 152
Mac command entries match the expected idle pose and all 116 entrance
framebuffer and palette comparisons pass. This probe verifies the command
table. It does not display a fight frame or advance gameplay.

```sh
python3 -B tools/probe_128k_handoff_stream.py --assets build/128k-current/cropped \
  --out build/128k-current/sandman-mac-publish --match 11 --round 2 \
  --verify-all-frames --prepare-opening-mac --common-first
```

Adding `--scan-opening-fight` to that Sandman round-two command selects
the shipping fight raster after publishing the captured opponent and
idle Mac commands. The diagnostic points the ring and clean crowd reads
at their prepared two-bank addresses. In CUEX the first fight scan
starts and finishes on field 469, and all 116 entrance frame and
palette comparisons still pass. This snapshot uses the captured
opponent position and a clean crowd strip. It does not run the live
HUD, crowd update, or first game-core update, so visual parity with the
shipping first fight frame and live gameplay resume remain unverified.

With `--opening-reference build/128k-current/sandman-reference`, the
diagnostic uses the shipping return test's HUD state and the actual
post-update Sandman pose (34). The original capture's selector resolves
to pose 32 before the shipping game advances. The shipping HUD routine
writes to the prepared ring in bank zero, finishing at field 154. At
field 469 the test matches all 1,280 HUD bytes, all 152 opponent row
commands after address translation and pixel lookup, and all 2,560 crowd
strip bytes. The shipping reference uses the clean crowd strip on this
field. These comparisons cover raster inputs. The diagnostic still uses
captured fight state and does not advance the native game core.

Generate the reference with `tools/capture_sandman_opening_reference.py`
using a private CUEX instance and `PUNCHOUT_PROBE_DIR` set to
`default/crowd-playable`. The two-bank results are in
`build/128k-current/sandman-opening-verified/stream-timing.json`.

The packed fight reader now feeds the existing `PO_TableByte`,
`PO_TableWord`, and `PO_TableCopy` APIs. Its Sandman sweep matches
all 5,013 mapped gameplay bytes while the fight raster is active.
The update probe runs the normal `PO_Frame` against the shipping
build's captured pre-update state, then applies the same round clock
restoration and compares all 1,172 bytes of core state.

With eight decoded pages in retired history the update completed
on field 471 and the fight scan began on field 472. Keeping the
gameplay pages literal costs 568 packed bytes and avoids all compressed
page misses on the opening update. That run reproduced the entire
core state, completed the update and fight scan on field 470, and
matched all of the previous HUD, sprite, crowd, and entrance checks.
Field 469 remains the shipping target. These checks use a captured
entry state and cover one update with the full game core, without
continuing the fight. The diagnostic remains a single padded
cartridge assembled using `packrom dependency=`.

See `build/128k-current/sandman-update-direct/stream-timing.json`.

```sh
python3 -B tools/probe_128k_handoff_stream.py --assets build/128k-current/cropped \
  --out build/128k-current/sandman-update-direct --match 11 --round 2 \
  --verify-all-frames --prepare-opening-mac --common-first --scan-opening-fight \
  --opening-reference build/128k-current/sandman-core-reference \
  --check-opening-update --check-packed-tables --direct-tables
```

### Sandman round-two handoff on field 469

With `--prepare-opening-update`, the diagnostic runs the forced round-start
update once all streamed tables are resident. The update uses only direct
table reads while the movie owns the inflater scratch and history. It
computes the opening state by field 465, publishes the state on field
469, and uses the resulting opponent selector and position to select the
prepared pose. The fight raster starts and finishes on field 469. All
1,172 core-state bytes and all 116 entrance frames and palettes match.

The shipping reference freezes the display after handoff so the
emulator can capture the published opening frame without advancing
the game. The two-bank diagnostic installs the clean crowd profile's
palette in the same layout as the shipping raster. The two 620-by-456
captures match pixel for pixel, with zero RGB differences.

Generate the frozen reference using
`tools/capture_sandman_opening_reference.py` against the shipping
cartridge in a private CUEX instance. Run the command above with that
reference directory and append `--prepare-opening-update`. Results
are in `build/128k-current/sandman-field469-parity/stream-timing.json`.
This diagnostic uses a captured pre-update state and stops advancing
the core after the opening update. It still requires integration with
the live round entry and the ongoing fight loop before release.

### Cold opponent-page reads after handoff

The packed fight reader can now use the bounded AVR assembly decoder for
compressed pages of up to 192 bytes. It decodes into the fight's raster
scratch and retries if scanout interrupts it. Larger compressed pages
still decode in chunks and literal pages copy directly. The diagnostic
can also resolve the Sandman gameplay range directory in flash.

With raster active and the benchmark aligned to the same point in each
field, reading and verifying eight cold pose-35 pages took 1,315,309 clocks,
down from 1,392,435 with the C decoder. The assembly path added 334 bytes
of application flash. Both builds matched all 2,048 sampled bytes and
preserved the field-469 opening, including pixel parity. These are
page-read measurements. Rendering a complete changing pose within one
field is still open.

The paired reports are under `build/128k-current/sandman-fixed-baseline`
and `build/128k-current/sandman-fixed-fast`. Append
`--flash-table-directory --check-cold-pose` to the field-469 probe and
add `--fast-packed-decode` for the assembly variant.

### Independent opponent pose streams

`probe_128k_pose_streams.py` replaces the random-access bitmap and
descriptor regions in the capacity calculation with one byte-LZ stream
per distinct pose. Each stream reconstructs the original indexed rows and
origins in display order. A small directory shares byte-identical poses.
The tool checks all 539 original pose entries against the shipping
cartridge. All 14 fight layouts fit when budgeting two decoded pose
buffers, expanded common graphics and audio, the ring, compact crowd
profiles and two crowd buffers. Sandman's archive occupies 43,714 bytes
and its calculated fight layout uses 110,848 bytes. The tightest layouts
leave 20,224 bytes before any additional workspace or transition storage.

The optional `--check-pose-inflate` test uses the stock linear inflater
on Sandman pose 35 after the field-469 check. It stages this one stream
from flash for the benchmark and blanks scanout before decoding because
the inflater and the fight raster share SRAM scratch. It takes 314,914
clocks and verifies all 4,864 output bytes including padding. The opening
scanout still matches the shipping build on field 469. The fight budget does not imply
that the entire pose archive can coexist with the entrance at these
addresses. Live decode scheduling and archive loading remain to be
integrated.

Reports are in `build/128k-current/pose-streams/report.json` and
`build/128k-current/sandman-pose-stream-final/stream-timing.json`.

### Pose preparation with active scanout

The independent-block variant adds a byte length per block and uses a
literal block whenever the compressed input exceeds the assembly decoder's
192-byte limit. All 539 pose entries decode exactly. The calculated
Sandman fight layout uses 124,672 bytes, and the tightest layouts leave
6,400 bytes before transition storage and other workspace.

With `--check-scheduled-pose`, the AVR builds pose 35 in a second
buffer during blanking on both sides of the active fight raster. It
checks the raster epoch around each block. In CUEX the 4,620 bytes
finish two fields after the benchmark starts, and the next field scans
the new pose. The existing command table stays intact through decode.
Publication matches all 152 opponent command entries and preserves
the Mac commands. Sandman's original field-469 opening continues to
match the shipping frame.

See `build/128k-current/pose-blocks/report.json` and
`build/128k-current/sandman-scheduled-pose-final/stream-timing.json`.
The diagnostic stages one selected pose from flash. It still needs the
runtime archive loader and prediction or scheduling for gameplay-selected
poses.

### Reusing indexed opponent rows

The reference-pose variant compares each target row against the fixed
reference and against new rows already assigned a slot. It keeps the
target pose's own origin for every row. The archive budget test
compresses indexes, origins and new pixels together, then decodes
and compares the original pose for every distinct entry. All fourteen
calculated layouts fit with expanded common assets, a fixed reference
and two buffers for the largest replacement. The minimum free space
is 4,608 bytes before transition storage and other workspace.

Sandman's synthetic pose 34 to 35 switch decodes 1,944 bytes, including
indexes and origins, in one field. The full-pose baseline decodes
4,620 bytes in two fields. Measured elapsed clocks were 510,074 and
1,383,278 respectively, including active scanout and blanking waits.
The replacement is scanned on the second field, against the third
for the baseline. All 152 resulting opponent row commands address
the expected pixels, the Mac commands stay intact and the original
opening frame remains pixel-exact on field 469.

Use `probe_128k_pose_streams.py --anchor-rows` for the roster calculation.
Add `--reuse-pose-rows` to the scheduled-pose test for the AVR comparison.
Reports are in `build/128k-current/pose-anchor/report.json` and
`build/128k-current/sandman-rows-{full,archive}/stream-timing.json`.
The AVR test stages one replacement from flash and selects it explicitly.
The runtime still needs to load the archive and drive the switch from the
game core.

### Cartridge-backed pose records

The scheduled-pose test now has a `--stream-pose-record` path. It appends
one sector-padded record after the fight payload in the same `.uze` and
streams it into retired SPI history during blanking. The decoder takes
each length and block directly from SPI RAM and bounds the reads by the
record's allocation. The test keeps the opening pose active during both
the transfer and the decode.

The Sandman replacement occupies two sectors and decodes to 1,944 bytes.
All 152 raster commands and referenced pixels match. The opening still
matches the shipping image on field 469. On-demand I/O takes two fields,
and the replacement scans on field five from the start of loading. The
flash-backed replacement scans on field two. The cartridge-backed
path needs prefetching to meet that timing. This test requests a fixed
pose after the handoff.

Append `--stream-pose-record` to the scheduled row-reuse test. The report
is in `build/128k-current/sandman-pose-record-final/stream-timing.json`.

### Prefetching a pose record during the entrance

Adding `--prefetch-pose-record` reuses the gap between the two cropped
framebuffers. The host checks that the appended sectors fit outside both
framebuffer spans. Once the forced opening update finishes, the entrance
loop uses the existing blanking-time SD loader to read the two pose sectors.
The test reads those sectors back alongside the other streamed fight data.
No additional file is needed beside the padded diagnostic cartridge.

For Sandman round two the normal and slow emulator presets finish
loading on field 467. All 116 entrance frames and palettes match, opening state and scanout
still publish on field 469, and the later requested pose scans two fields
after decode starts, matching the flash-backed schedule. This is a fixed
pose request in the Sandman diagnostic. The full game's round entry,
gameplay loop and opponent archive selection still need integration.
See `build/128k-current/sandman-prefetched-pose/stream-timing.json`.

### First pose requested by the game core

The shipping Sandman round-two capture can record the opponent pose at each
published fight update with `capture_sandman_opening_reference.py
--trace-updates 100`. With neutral input, pose 34 stays active through
update four. Pose 33 is requested on update five and pose 35 on update nine.

Adding `--verify-first-pose-request` to the prefetch test chooses the first
replacement from this trace. Beginning the field after handoff, the
diagnostic reads the controller and calls `PO_Frame` once per field.
It decodes the prefetched record between updates and moves the table
sweep after the switch. All five runtime requests match. The diagnostic
publishes pose 33 on field 474 and scans it on 475, matching the shipping
capture at five and six fields after handoff. The capture option
`--stop-after-first-switch` records both markers.

The continuous run checks the field-469 opening state and raster inputs
and verifies all 152 opponent pixel rows at the switch. Pixel-exact
screenshot validation remains in the separate held-frame run. The
continuous test uses a captured starting state and fixed raster position
and stops advancing gameplay after the first switch. See
`build/128k-current/sandman-continuous-first-request/stream-timing.json`.

### Prefetching through the second gameplay request

The two-request variant reads the pose-35 record from the same padded
cartridge while pose 33 waits for its gameplay request. It gives
publication priority at update five and completes any remaining transfer
while later updates continue. It decodes into a separate buffer so pose
33 remains valid throughout preparation.

Nine consecutive core updates request the same poses as the shipping
capture. Pose 33 publishes on field 474 and scans on 475. Pose 35 publishes
on field 478 and scans on 479. Both sets of 152 raster commands and
referenced pixel rows match, and the Mac commands stay intact. The test
checks all 116 entrance frames and palettes and the field-469 opening
state and scanout. It uses the existing captured entry state and fixed
raster position, and stops advancing the core after update nine.

Append `--verify-second-pose-request` to the continuous first-request
command. The shipping capture option `--stop-at-pose-index 35` records
the second transition's publication and scan fields. Pass that capture's
`first-pose-switch.json` with `--second-switch-reference` to compare
both timing markers. Normal results are in
`build/128k-current/sandman-two-requests/stream-timing.json`.
The slow SD preset also matches both deadlines, with its explicit
shipping second-switch comparison in
`build/128k-current/sandman-two-requests-slow/stream-timing.json`.

### Sustained idle animation and live HUD through update 65

The `--verify-idle-updates 65` variant continues the two-request test
through Sandman's complete opening idle cycle. It calls the game core
once per field and publishes the selected pose using the core's current
horizontal and vertical coordinates. Poses 34, 33 and 35 share the fixed
anchor and the two decoded replacement buffers. Row indexes and origins
come from the resident SPI metadata rather than another flash table.
That change saves 1,176 flash bytes; adding live HUD calls leaves the
complete diagnostic at 59,846 bytes, with 1,594 bytes free.

The HUD now runs after each of the 65 updates, using the two-bank ring
buffer. The capture tool's `--trace-core-state --trace-hud` options save
the shipping core and HUD at each update. Updates 10 through 65 match all
1,172 core bytes and all 1,280 HUD bytes at every checkpoint. This includes
the HUD changes at updates 24 and 48. Those 56 publications also match
all 8,512 opponent raster rows, their horizontal origins, and the retained
Mac commands. Every publication reaches its expected field. The earlier
pose switches still publish/scan on fields 474/475 and 478/479.

Normal and SLOW SD runs both pass. Both retain all 116 exact entrance
buffer/palette checkpoints, zero late movie commits, and the field-469
opening state, HUD, crowd buffers and fight scanout checks. Reports:

- `build/128k-current/sandman-idle-cycle/stream-timing.json`
- `build/128k-current/sandman-idle-cycle-slow/stream-timing.json`

Reproduce with the previous two-request command plus
`--verify-idle-updates 65`, using the refreshed
`build/128k-current/sandman-live-pose-reference` capture. Add
`--sd-preset SLOW` for the second run. The generated cartridge remains
one padded `PORASTER.UZE`, declares two SPI banks, and concatenates its
asset payload via packrom's `dependency=` support. No runtime data file
is distributed beside it.

This remains a bounded diagnostic with a captured round-entry state and
neutral input. Update 66 requests the first attack pose, which is outside
the three resident idle poses. Live crowd recomposition, changing Mac
graphics, attack streaming, general round entry and full-game integration
remain unfinished. The ongoing checks establish opponent-row and HUD
parity, not full-frame screenshot parity after handoff. The shipping
256-KiB cartridge remains unchanged and passes its 39 release checks;
this diagnostic must not replace it as a playable release.

### Cartridge-backed attack windup through update 80

`--verify-attack-windup` extends the same neutral-input diagnostic to update
80. It appends poses 1 and 0 to the padded cartridge as independent block
records. The records occupy 3,432 bytes, padded to seven SD sectors. During
idle gameplay they load into retired entrance memory at 12,288 and decode
into separate buffers at 16,384 and 20,480. Each decoded pose occupies
3,864 bytes, including its row indexes and origins. These spans preserve
the three idle poses, ring, anchor, retained entrance audio and packed
fight/common/crowd resources.

The renderer now retains its published row table when the selected pose
and both coordinates are unchanged. Rebuilding the identical table every
field consumed the SD loader's blanking window. Retaining it allows the
loader and epoch-checked decoder to prepare both attack poses while the
core and HUD continue updating. Changed poses or coordinates still
publish a new table on their original field. No extra static SRAM is
introduced.

Normal and SLOW SD emulator runs pass through update 80. Both decoded buffers
match all 7,728 expected bytes before update 66. Pose 1 publishes on field
535 and pose 0 on 536, then they alternate on the shipping request fields
through update 78. Updates 79 and 80 return to the resident anchor. The
71 checkpoints from updates 10 through 80 match the full 1,172-byte core
state, the 1,280-byte HUD and all 10,792 opponent raster rows and origins.
Mac's existing row commands remain intact. The 116 entrance checkpoints
and field-469 handoff checks also pass with zero late movie commits.

The diagnostic uses 60,278 flash bytes, leaving 1,162 bytes free. Its
236,544-byte `PORASTER.UZE` includes the concatenated asset payload via
`dependency=` and requires no accompanying runtime file. The report is
`build/128k-current/sandman-attack-windup/stream-timing.json`.
The slow preset report is
`build/128k-current/sandman-attack-windup-slow/stream-timing.json`.
Run the preceding two-request command with `--verify-attack-windup`
instead of `--verify-idle-updates 65` to reproduce it.

This is still a bounded rendering diagnostic. Update 81 requests pose 17;
the later hit changes Mac's graphics too. General pose-archive scheduling,
live crowd composition, changing Mac graphics and full-game integration
remain necessary before releasing a playable 128-KiB cartridge. These
checks do not establish full-frame screenshot parity after handoff.

### Punch and Mac hit reaction through update 100

`--verify-attack-impact` adds Sandman's pose 17 and Mac's first hit pose
to the bounded neutral-input run. After preparing the two windup records,
the loader reads the punch record into retired memory at zero and decodes
it into the remaining gap at 8,704. Its 3,544 decoded bytes end before the
record buffer at 12,288. All three attack buffers, totaling 11,272 bytes,
match their expected contents before update 66. No idle pose is evicted.

Mac's hit descriptors use the existing compiled row graphics, relocated
to this diagnostic's flash addresses. The game core's hitstun action and
timer select the reaction; the diagnostic does not force a hit at a fixed
update. His idle commands stay resident until the transition, then the
new row table publishes with the shipping origin and height. The two
consumed event latches are cleared between updates so the core continues
with the same state as the shipping loop.

Normal and SLOW SD runs pass through update 100. Updates 10 through 100 match
all 1,172 core-state bytes and 1,280 HUD bytes at each of 91 checkpoints,
including the impact's stamina/health display changes. All 13,832 opponent
raster rows and origins match. Mac's row commands match the idle pose
through update 86 and the hit pose at each of updates 87 through 100.
Pose 17 publishes on field 550; Mac's hit reaction publishes on field
556. Every checked update reaches the shipping field. The 116 exact
entrance checkpoints and the field-469 handoff remain intact.

The diagnostic uses 60,800 flash bytes, leaving 640 bytes free, with the
same static SRAM allocation as the preceding diagnostic. Its single
padded `PORASTER.UZE` is 238,592 bytes including the concatenated payload;
no accompanying runtime data file is required. The normal report is
`build/128k-current/sandman-attack-impact/stream-timing.json`. Reproduce
with the preceding two-request command and `--verify-attack-impact`.
The slow preset report is
`build/128k-current/sandman-attack-impact-slow/stream-timing.json`.

This still starts from captured round-entry state and tests a limited
neutral-input sequence. Full pose-archive scheduling, live crowd
composition, general Mac animation, fight audio/effect integration and
full-game integration remain necessary. Opponent rows, Mac commands and
HUD checks do not establish full-frame screenshot parity after handoff.
The playable shipping cartridge remains the unchanged 256-KiB build.

### Two-bank live crowd compositor

`--verify-live-crowd` adds a compositor that reads the native indexed
background, profile lookup and currently decoded opponent rows. It writes
the inactive crowd buffer, restores the preceding sprite's bounds, then
publishes the completed buffer atomically. The two buffers are at 40,460
and 43,084; the ring's unchanged crowd strip at 32,512 supplies restoration
pixels. Each buffer retains its own 64-byte bounds table. Lookup and row
metadata share existing `po_lines` scratch and reload after an epoch change.
No static SRAM is added by the compositor.

The loader appends 8,192 bytes containing the native crowd resource to the
same padded cartridge and stages it at 114,688 through 122,879. Its 7,693
meaningful bytes are verified by update 100. The earlier decoded attack
buffers still match before update 66. The captured entry fixture is now
stored as 403 bytes of zero-run/literal packets, recovering flash space
from its original 1,172-byte representation. The larger crowd diagnostic
keeps request expectations on the host and retains the native crowd
resource instead of overwriting it with the exhaustive table sweep. That
separate sweep remains in the preceding attack-impact diagnostic.

All 91 gameplay checkpoints through update 100 retain matching core,
HUD, opponent rows and Mac commands, with matching crowd pixels as well.
Those neutral-input poses keep their opaque pixels below the crowd band;
they do not independently exercise head/crowd blending. The additional
54 compositor cases use the six resident poses, X offsets -9, 0 and 24,
and top positions 24, 48 and 63. Thirty-three cases change the crowd strip.
Each resulting 2,560-byte strip is checked against direct indexed-pixel
composition, including RGB lookup validation and cleanup when the sprite
leaves the band. Palette checks reconstruct the shared cells from the
saved crowd shadow, as top scanout does, rather than sampling their
foreground body-color values.

The normal and slow reports use these paths:

- `build/128k-current/sandman-live-crowd/stream-timing.json`
- `build/128k-current/sandman-live-crowd-slow/stream-timing.json`

The current diagnostic uses 61,172 flash bytes, leaving 268 bytes free,
and packages as one 246,784-byte padded `PORASTER.UZE` using `dependency=`.
The shared linker helper now rejects programs over 61,440 bytes before
invoking packrom, which otherwise truncates instructions beyond that limit.

Cold crowd compositions can take two display fields. The component cases
deliberately move the sprite into the crowd after the bounded gameplay
sequence; they are not a complete fight or a full-frame screenshot test.
Further scheduling work is needed for early crowd intersections and
general gameplay, along with all-pose streaming, general Mac animation,
audio/effects and full-game integration. The field-469 opening handoff and
all 116 entrance buffer/palette checkpoints remain required. This stays a
diagnostic and must not replace the playable 256-KiB cartridge.

### Reusing the punch buffer through update 200

The extended shipping capture in
`build/128k-current/sandman-extended-reference` records 200 updates, with
the first 100 core and HUD snapshots identical to the preceding reference.
`--verify-live-crowd --verify-gameplay-updates 200` now checks both punches
and Mac's recovery between them. Use this capture as `--opening-reference`.

Mac's hit table switches back to the retained idle table on update 106,
then handles the second hit and another return to idle. After the first
punch is no longer displayed, the loader replaces pose 17 in the buffer
at 8,704 with pose 21. The replacement record adds four sectors to the same
cartridge; all 3,544 decoded bytes match before update 167 requests it.
The idle and windup buffers stay resident. This tests eviction and reuse
without another pose buffer, rather than reserving storage for every
successive animation frame.

The extended slow-SD test exposed an update-116 publication overrun.
Replacement decoding now uses earlier blanking slots, and background
transfers get first access to that window before audio service. Fight-time
SD reads use `po_lines` directly, avoiding the former 512-byte sector-buffer
backup and 512-byte restore around each read. The SD buffer pointer returns
to `sector` after the operation, including error and FAT-advance paths.
Entrance streaming retains its existing sector-preservation path.

A full sector needs 512 scratch bytes, so this diagnostic expands
`po_lines` from 448 to 512 bytes. This costs 64 internal SRAM bytes and
does not increase SPI RAM use. The verifier checks a stack watermark
through entrance playback, core updates, SD reads and crowd composition.
The slow-SD run retains 37 untouched guard bytes in this bounded test;
that is not a full-game stack guarantee. The captured entry state's
zero-run representation also merges isolated zero bytes into literals,
reducing its stored data further without changing the restored state.

Crowd restoration now copies only the exposed portions of a back buffer's
old sprite bounds. Pixels that the new sprite will replace do not need a
separate restore. Unchanged bounds are not rewritten. The 54-case test
still includes overlap and cleanup cases, now using pose 21 in place of
the evicted pose 17. Its pose/top/X combinations are enumerated with small
axis arrays rather than a repeated 162-byte tuple table. Cold compositions
can still take two fields; this change does not establish one-field
composition for every case.

The 200-update run checks all 1,172 core bytes, all 1,280 HUD bytes, crowd
pixels and Mac commands at 191 checkpoints, plus 29,032 opponent raster
rows and their origins. All 116 entrance checkpoints and the field-469
handoff remain exact. Reports reuse the normal and slow `sandman-live-crowd`
paths above. The padded diagnostic cartridge is 248,832 bytes including
its concatenated asset payload, with a 61,386-byte program (54 bytes free).

This is still a neutral-input diagnostic with captured round-entry state,
not the complete playable 128-KiB game. General pose scheduling, arbitrary
Mac actions, other fighters and round flows, early crowd intersections,
and fight audio/effects remain to be integrated and validated. The
shipping 256-KiB cartridge remains unchanged.

### Persistent crowd bounds in existing sector scratch

The compositor now keeps the inactive buffer's 64-byte bounds table in
`po_lines[448:512]` for the duration of a composition. Fight scanout clears
only bytes 0 through 447, so these bounds survive raster interrupts.
The 320-byte profile lookup still reloads after an epoch change, while
completed row bounds remain intact. The full bounds table is read once
and written once, replacing 32 small reads and up to 32 small writes.
SD loading and composition own scratch at separate times; the bounds are
committed to SPI before the compositor releases it.

The identical-pose/position check now runs before the opaque-bounds read,
including when the sprite is outside the crowd band. This also avoids
repeated header reads for unchanged clean strips. The generated program
remains 61,386 bytes, with no additional static SRAM or SPI RAM. The build
tool's `--build-only` option permits size/layout checks before emulator
validation; it does not imply that gameplay tests have passed.

Do not extend the raster's scratch clear past byte 447 without relocating
or preserving the persistent bounds. Whole-bout input/cadence validation
and the remaining full-game integration are still required.

Normal and SLOW SD validation both pass the 200-update sequence, all 116
entrance checkpoints, the field-469 handoff and all 54 crowd pixel/palette
cases. The stack watermark remains 37 untouched bytes. The 54-case sequence
still totals 50 display fields, with a two-field maximum: fewer bounds
transactions have not yet improved this measured display cadence.
The single padded diagnostic remains 248,832 bytes. Its SHA-256 is
`8208290335cd45aac492e7afa9b2d448dbef750ebd8bdbc8ef30e5d9c46cbcd0`.

### Bulk crowd metadata reads and build-time measurement

The compositor now fetches a 32-row index/origin window into existing
scratch at offsets 320 and 352 whenever the interrupt epoch changes.
Only rows inside the native opaque bounds are interpreted. Metadata is
copied to locals and the epoch checked before it can control a pixel read
or output width. The profile lookup occupies bytes 0..319 and persistent
back-buffer bounds remain at 448..511, so no allocation grows.

Zero-byte debugger markers measure construction before the publication
wait, including any raster interrupts during construction. The retained
baseline is `build/128k-current/crowd-work-baseline.json`. Across the same
54 cases, aggregate build clocks fall from 10,827,787 to 10,708,803 (1.10%).
The maximum rises from 556,394 to 561,493 clocks; total display fields
remain 50, with a two-field maximum. This improves aggregate cost, not
worst-case cadence.

Normal and SLOW runs have identical timing arrays and pass the 200-update
core/HUD/graphics checks, all 54 crowd pixel/palette cases, all 116 entrance
checkpoints and the field-469 handoff. The stack guard remains 37 bytes.
The program uses 61,406 bytes (34 free); the single padded cartridge stays
248,832 bytes, SHA-256
`4e2013169a3cce6f3e0f028b735ec6afa523f76c28e971ae644948c973d60899`.
This remains a bounded diagnostic; full-game integration is unfinished.

### Aligned triplet lookup

The compact crowd encoder now uses a page-aligned 256-byte code table
inside existing scratch. Displacements remain at bytes 0..63, the aligned
table ends before byte 384, row indexes/origins occupy 384..447, and the
interrupt-persistent bounds stay at 448..511. The linker defines the lookup
alias and checks that neither displacement accesses nor the code table
cross their permitted regions. The original native encoder remains intact
for the retained training renderer.

`CompactCrowdEncode` saves three cycles per triplet. The linked-AVR test
`tools/test_compact_crowd_encode.py` checks all 4,096 indexed triplets in
both nibble alignments plus multi-triplet/empty cases: 8,288 cases with
exact output, read/write guards and AVR calling-convention checks.

To fund the new kernel, the 61 hit-row origins are prepared in the unused
SPI gap before Mac's idle descriptors. Mac's idle record consequently
moves from 45,708 to 45,769; both hit and idle origins are read from SPI.
Verifier field offsets are absolute assembler symbols rather than a flash
array. The live-crowd option defaults to the shared 100-update path unless
an explicit longer update count is requested.

Against the preceding unaligned build, aggregate construction clocks fall
from 10,708,803 to 10,668,645. The maximum falls from 561,493 to 547,581
(2.48%), and the 54-case display-field total falls from 50 to 48. Some cold
cases still require two fields. Timings include raster interrupts and
exclude the final publication wait; `crowd-unaligned-baseline.json` retains
the preceding measurements.

Normal and SLOW runs have identical timing arrays and pass all 200-update
state/HUD/graphics comparisons, 54 crowd pixel/palette cases, 116 entrance
checkpoints and the field-469 handoff. The stack guard is 38 bytes. No
static SRAM grows. The 61,438-byte program has only two bytes of flash
headroom; the padded diagnostic stays 248,832 bytes with SHA-256
`f417a4a07c594305ed5f47d53aa8fd92566f03ad0b136f30be9f7618429bd57d`.
This is not a complete playable 128-KiB release.

### Post-link Mac descriptors recover 366 flash bytes

Both Mac descriptor records now reside in SPI RAM: the hit record occupies
45,708..45,892 and idle occupies 45,893..46,077, ending before the packed
fight resource at 46,080. They use the previously unused gap; the SPI RAM
requirement remains 128 KiB. Publishing either pose copies all three
descriptor planes directly from SPI instead of copying origins and then
rebuilding row addresses from flash tables. The two flash address tables
and their rebuilding loops are no longer linked.

The final row-code addresses are known only after linking. A payload
transform patches their low/high planes into literal prep blocks before
packrom concatenates the dependency. The hook must preserve payload length.
All other prep blocks may choose the existing optimal byte-LZ parser with
a 255-byte history limit. This keeps the two literal descriptor blocks
within the original prep-sector budget; no extra runtime SD file or sector
is needed. `test_relocated_mac_payload.py` independently decodes the actual
padded cartridge, checks all 122 row addresses against its linked symbols,
and verifies the remaining graphics, headers and origins are unchanged.

Normal and SLOW runs pass all 191 checkpoints through update 200, all
29,032 opponent rows, Mac commands, HUD and crowd pixels, 54 crowd
pixel/palette cases, 116 entrance checkpoints and the field-469 handoff.
The stack guard remains 38 bytes and the aligned encoder passes all 8,288
linked-AVR cases. The unchanged shipping cartridge still passes 39 release
checks.

The diagnostic program shrinks from 61,438 to 61,072 bytes, recovering
366 bytes and leaving 368 free. Its single padded `.uze` remains 248,832
bytes, SHA-256
`e79241a271bc61230682793e289549df2377b4e8cfe14591537ca5d279722d12`.
Cold crowd builds can still take two fields, and complete game integration
remains unfinished.

### Lossless packed opening palette

The opening's 592 palette bytes contain ten distinct RGB332 values. The
generator now stores their 296 packed index bytes and a ten-byte codebook,
then decodes the same header colors and three crowd lookup planes during
handoff. Palettes with more than sixteen values retain the original byte
copy path. No color is approximated or removed, and no RAM allocation grows.

`test_fight_palette_decode.py` executes the linked decoder against all
100 valid codebook pairs, all four actual palette-copy segments, and long
copies crossing source/output page boundaries. Its 106 cases check exact
output, write guards and AVR calling-convention preservation. The live
slow-SD handoff check also explicitly compares the six saved body colors
with the native fight header. Normal and SLOW runs retain all 191 update
checkpoints through update 200, 54 crowd pixel/palette cases, 116 entrance
checkpoints, the field-469 first fight frame and the 38-byte stack guard.
Crowd-build timing is unchanged.

The program shrinks from 61,072 to 60,834 bytes, recovering another 238
bytes and leaving 606 free. The single padded diagnostic remains 248,832
bytes; its SHA-256 is
`47a2fc3cb49e93fe5e6c248c0f602a66877496812fe558905062bf1451ccfe6e`.
Complete playable-game integration and two-field cold crowd cases remain
unfinished.


### Faster packed palette copy and alternating crowd encoding

`FightPaletteDecode.s` now decodes both nibbles of each packed palette byte
in one iteration. A 16-byte-aligned flash codebook allows either index to
be added without a page carry. The builder and linked decoder test reject
an unaligned codebook. The four actual opening copies take 233, 2,609,
2,609 and 2,609 modeled AVR CPU cycles, down from 301, 3,557, 3,557 and
3,557: 8,060 total versus 10,972, a 26.5% reduction. This is a one-time
handoff copy measurement, not a gameplay frame-rate claim. The decoder
adds ten flash bytes and no RAM; its 107 cases include a zero-byte copy,
all valid codebook pairs, source/output page crossings, exact write guards
and AVR ABI preservation. The test extracts flash from the current linked
ELF rather than reusing another probe's binary.

`CompactCrowdEncode` alternates its even/odd nibble paths directly. Two
copies of the lookup sequence remove the repeated parity test, toggle
and even-path jump. A 23-triplet row takes 734/731 cycles depending on
initial nibble position, down from 868/864 in the preceding aligned
encoder: about 15.4% less time. This kernel is used by the live crowd
compositor. The additional cost is 34 flash bytes and no RAM. Its 8,352
linked-AVR cases cover all 4,096 triplets at both alignments, longer rows
through the full 255-triplet byte-count limit, zero count, memory guards
and ABI preservation. Exact cycle assertions cover both starting positions.

Both default and SLOW SD runs produce identical cartridges and timing arrays.
Across the 54 crowd fixtures, measured build cycles fall from 10,668,256 to
10,564,413 (0.97%), and total fields fall from 46 to 44. The maximum build
falls from 547,583 to 543,681 cycles. These measurements include raster
interrupts and exclude the publication wait; individual cases can shift with
interrupt phase. Cold cases still reach two fields. This is not a whole-game
frame-rate measurement. The previous full timing report is retained as
`build/128k-current/crowd-paired-loop-baseline.json`.

Both runs retain the field-469 opening update and completed first fight
raster, six exact body colors, all 116 entrance checkpoints without lateness,
191 core/HUD/crowd checkpoints through update 200, 29,032 opponent rows and
all 54 crowd pixel/palette fixtures. The stack guard remains 38 bytes. The
122 post-link Mac row addresses and the remaining prep graphics match their
linked cartridge. All 39 unchanged shipping-cartridge checks still pass.

The program is 60,878 bytes, leaving 562 bytes free; neither SRAM nor SPI
RAM usage grows. The single padded diagnostic remains 248,832 bytes and
declares two 64-KiB SPI banks. Packrom concatenates `dependency=frames.dat`,
then the intermediate file is removed; deployment needs only `PORASTER.UZE`.
Its SHA-256 is
`ffffc3bea0674ddef1403a6d67ccb1796f0597737e49bdf9b8c771b2545f6896`.
`build/128k-current/speed-validation.json` records the combined checks.
Full playable-game integration remains unfinished; the shipping 256-KiB
cartridge has not been replaced.


### Skip transparent bytes and directly copy aligned opaque bytes

The compact compositor now calls `CompactCrowdBlend` from its own assembly
unit. It advances over fully transparent bytes without touching the
background, and copies fully opaque bytes at even nibble alignment without
reading the destination. Partial bytes retain the other background nibble;
odd alignment still preserves both boundary nibbles. The legacy blender
remains available for the existing renderer. No interrupt masking, extra
scratch storage or source graphics changes are introduced.

The 54 crowd fixtures contain 666 active sprite rows: 304 at even and 362
at odd nibble alignment. Of their 21,312 source bytes, 12,024 are completely
transparent and 8,478 completely opaque. Running those rows through both
linked kernels takes 463,722 modeled CPU cycles in the legacy blender and
332,758 in the compact blender, a 28.2% reduction. This is a blender-only
measurement without raster interrupts. The transparent-byte check adds
work to dense odd-aligned rows, so this is an aggregate improvement for
these sparse sprites rather than a universal per-row speedup.

`test_compact_crowd_blend.py` checks 9,002 cases against an independent pixel
model and the linked legacy routine: every source byte at all sixteen
background nibble values and both alignments, zero/long copies through 255
bytes, page crossings, all fixture rows, exact write/read guards and AVR
ABI preservation. It also asserts that fully transparent rows issue no
output writes and aligned opaque rows never read the background.

Default and SLOW SD runs produce the same cartridge and timing arrays. The
54-case compositor test falls from 10,564,413 to 9,303,054 measured build
cycles (11.9%), with 43 total fields instead of 44 and a maximum of two.
The maximum individual build falls from 543,681 to 533,954 cycles. These
measurements include raster interrupts and exclude the publication wait;
interrupt phase accounts for part of the aggregate improvement as some
builds now finish before the expensive raster interval. They do not measure
whole-game frame rate. The preceding full report is retained in
`build/128k-current/crowd-blend-baseline.json`.

Both runs preserve all 116 entrance buffer/palette checkpoints with no late
commits, the opening update and completed first fight raster on field 469,
all six body colors, 191 core/HUD/crowd checkpoints through update 200,
29,032 opponent rows, all 54 crowd pixel/palette cases and a 38-byte stack
guard. The palette, encoder and relocated Mac-payload checks also pass
against both final ELFs/cartridges. The 256-KiB shipping cartridge remains
unchanged and passes its 39 release checks.

This diagnostic uses 61,014 program bytes, leaving 426 free: a net increase
of 136 bytes. Static data/BSS remain 42/2,638 bytes, and SPI RAM remains
128 KiB. The single padded `PORASTER.UZE` remains 248,832 bytes, declares two
SPI banks and contains the packrom dependency payload; no runtime sidecar
is required. SHA-256:
`2c813012c053ce61302dc9df74da2d5e2580b8d28c9e899b1c27e72e98c776a3`.
The current combined checks are in `build/128k-current/speed-validation.json`.
Complete playable-game integration remains unfinished.

### Cooperative scheduling experiment and complete neutral-bout audit

The opt-in `--cooperative-crowd` generator path splits a build into bounded
service calls and an explicit publication step. It reuses the compact
renderer's unused `CrowdState` cache counters for target, pose, coordinates,
profile and next-row state. The inactive buffer's bounds are checkpointed to
SPI between calls because SD and raster work can reuse the shared scratch.
The main loop services pending work while waiting for the next update; body
publication uses the completed job's coordinates to keep head/body identity
consistent. Calls reserve time before the countdown reaches the field
boundary and before the active raster. The fixture harness asserts that
every service call finishes in the field in which it started (error 88).

Default and SLOW cartridges are identical, with SHA-256
`f15059bb5bf19ee205e3c39cc9feccfef388b372e24608625194ccda0df5959a`.
Both retain all 116 entrance checkpoints, field 469, 191 core/HUD/crowd
checkpoints through update 200, 29,032 opponent rows and all 54 cold crowd
pixel/palette fixtures. The palette/encoder/blender/Mac-payload tests pass
against the linked artifacts. Program flash is 61,400 bytes (40 free), static
RAM is unchanged, and the stack guard is 33 bytes. The artifact is still one
padded 248,832-byte `.uze` with a concatenated dependency and two SPI banks.

The experiment is **not promoted**: maximum cold completion grows from two
fields to six, with 132 total fixture fields instead of 43. Calls yield
safely, but repeated preparation/checkpoint overhead and the restricted work
windows delay the finished image. The 200-update neutral gameplay trace has
no head/crowd overlap; the separate 54 fixtures establish pixels and service
boundaries, not cold-build gameplay cadence. The cooperative mode is opt-in;
the default generator still reproduces the preceding verified cartridge and
ELF byte for byte. `cooperative-crowd-validation.json` records this decision.

`capture_sandman_opening_reference.py --whole-bout --trace-updates 5000`
now follows the 256-KiB shipping runtime from the Sandman round-two handoff
through its final fight-over result with neutral input. AVR compilation
exports `offsetof(PunchOutCore,round_flow)` for the actual packed structure
(995 in this build), so the final phase is detected at update completion.
It does not wait for another fighter publication after the result transition.
The completed reference has 979 updates and ends at relative display field
987. Consecutive publications have 970 one-field intervals and eight
two-field intervals. The delayed updates are 499, 503, 510, 513, 515, 519,
522 and 529; they occur during Mac's knockdown as the opponent overlaps the
crowd strip. Core-update timestamps can occur twice within one display field;
publication intervals are the relevant visible pacing measurement.

The 128-KiB runtime still stops at update 200. The reference first requests
retired pose 17 at update 339, then a new Mac pose (14) at 432. Opponent
poses 4, 3 and 2 and many more Mac poses follow. These content/loader gaps
must be closed before this runtime can finish the measured bout.
`audit_128k_bout_pacing.py` records the reference cadence and these concrete
coverage failures in `bout-pacing-audit.json`; `--require-complete` returns
failure while whole-bout verification is incomplete. This reference covers
neutral play from round two to the result, not arbitrary-input bouts or all
rounds from the initial bell. Full 128-KiB whole-bout pacing is **unverified**.

The next scheduling step needs useful crowd results prepared before the
request, with a cache/loader lifetime that survives later pose reuse. A
background worker alone does not eliminate the visible delay. Keep the
verified default and shipping cartridge unchanged while addressing these
coverage and preparation requirements.


### Retained punch record and relocated initial Mac fall descriptors

The extended neutral-play path now keeps pose 17 at SPI address 12,416
instead of retiring it when pose 21 replaces the record at 8,704. Its
3,544-byte record ends at 15,960, before windup pose 1 at 16,384. This
space initially holds the compressed windup stream; both windup records
are fully consumed before decoding punch 17 begins at block 32. There is
no extra SD read or runtime record copy. Pose 21 retains its own existing
slot, so the returning punch at update 339 can use the same decoded record.
The extended update loop uses a 16-bit counter to avoid wrapping at 256.
The 200-update mode retains its preceding layout.

The new `fall_mac_packet` directory/planes occupy 3,992..5,527, inside the
gap after the 1,944-byte pose-33 record at 2,048 and before pose 35 at
6,656. The three-sector packet is streamed after update 200. Its eleven
native descriptors (0, 8, 10, 11 and 14..20) contain 423 rows. All needed
Mac drawing routines already exist in the linked raster code; their word
addresses are patched into this packet after linking. No sprite pixels or
origins are approximated. The initial knockdown selection reads the same
`po_mac_fall` table as the shipping runtime. Host checks now explicitly
compare every requested Mac frame, including idle, rather than permitting
an unsupported request to pass by retaining its predecessor.

`test_fall_mac_packet.py` independently parses the actual padded cartridge's
packet. It checks all directory entries, original heights/origins, untouched
origin planes, every row address against its ELF, zero padding and SPI
placement. The live test also compares all 1,536 SPI bytes at update 431,
before the first new fall pose at 432, then checks the published Mac row
commands against native descriptors.

The longer reference capture initially entered with a different RNG seed.
`capture_sandman_opening_reference.py --entry-state` now optionally aligns
one complete core snapshot at the pre-update handoff boundary. With the
original fixture, all first-200 core/HUD snapshots and entry graphics match
byte for byte; no per-update state correction occurs. The new aligned
complete-bout reference contains all 979 neutral updates, core snapshots
and HUD frames through fight-over, and exactly extends the aligned
431-update capture. Its known eight reference publication stalls remain.


The retained-pose milestone passes default/SLOW through update 431: 422
complete core/HUD/crowd comparisons, 64,144 opponent rows, all 54 crowd
fixtures and a 38-byte stack guard. All 3,544 bytes of the retained record
match at its return on field 339. Its program is 61,074 bytes (366 free),
with the same 248,832-byte padded cartridge. The subsequent fall milestone
passes through update 450 with 441 core/HUD/crowd/Mac comparisons and
67,032 opponent rows; the 1,536-byte packet is resident by 431. It uses
61,366 program bytes (74 free), a 35-byte stack guard, and one padded
250,368-byte `.uze`. Neither milestone is a whole-bout pass.

### Pose 4 and actual crowd overlap through update 498

Pose 17's final request in the aligned neutral reference is update 364.
The extended count path retires it after update 370 and decodes pose 4 into
that same 12,416-byte-addressed slot. Pose 4's 1,944 native bytes are padded
with 1,600 unreachable zero bytes to retain the existing 3,544-byte,
14-block decoder format. Its compressed record fits 1,024 bytes and is
appended to the Mac packet. The complete 2,560-byte packet occupies
3,992..6,551, ending before pose 35 at 6,656. The extra decoder input starts
at 5,528, and its bounds are checked against 6,552. Requests for retired
pose 17 or an unprepared pose 4 fail explicitly.

All decode jobs use the conservative post-raster window, preserving both
update and loading deadlines while saving a second scheduling branch. The
Mac directory becomes available before the shared slot is replaced; its
lifetime is independent of the new pose decoder. `test_fall_mac_packet.py
--packet-bytes 2560` independently decodes the appended blocks and verifies
the complete native pose-4 metadata/pixels plus unused padding. The live
check matches the decoded SPI record at update 450, before pose 4's first
request at 451. Mac pose 11 uses the native hidden count publication.

An initial test started crowd work too late and missed update 477. The
verified path starts building immediately after the update/selector work,
then waits for the same safe boundary before changing palettes and the
visible front buffer. Clearing a head from the strip also waits for that
boundary. Warm returns retain the caller's publication wait. The clean
buffer's low byte is zero while both presentation buffers have nonzero
low bytes; the palette guard uses this fixed layout to avoid reading an
uninitialized profile on the clean path.

Default and SLOW runs now produce the same padded cartridge and pass
through update 498: 489 full 1,172-byte core states, HUD frames, crowd strips
and Mac descriptor frames, plus 74,328 opponent rows. This includes 22 real
head/crowd overlap fields, 477..498, beyond the separate 54 fixtures. All
116 entrance buffer/palette checkpoints and the field-469 opening update/
first raster remain exact, with no late entrance commits. The 54 fixtures
still reach two fields; the stack guard is 35 bytes. SRAM data/BSS remain
42/2,638 bytes and SPI RAM remains 128 KiB. The linked palette, encoder,
blender, prep-relocation and fall-packet checks all pass against both final
artifacts. Sparse paused-machine SPI reads are pipelined in batches of eight
to speed host verification; every source row and its flags are still checked.

The program is 61,434 bytes, leaving six free. The single padded diagnostic
is 251,392 bytes with its dependency payload included and no runtime SD
sidecar. SHA-256:
`ba46cde442b36dd7c435a961758a8d932389e7bf4890576ad6e72f7485bb95e8`.
See `build/128k-current/count-runtime-validation.json`. The default 200-update
mode and the 450-update milestone still reproduce their tested artifacts;
the 256-KiB shipping cartridge remains unchanged and passes 39 release checks.

### Dense crowd deadline remains at update 499

The explicit `--advance-gameplay` experiment prepares the next core update
and HUD before the publication boundary after update 450, while retaining
the proven loading schedule beforehand. Advancing from the opening starved
the background loader, so that variant was rejected. Preparation ahead of
publication never skips an update; the final field equality check still
rejects a missed publication. The experiment uses 61,424 program bytes
(16 free) and the same padded cartridge size.

Both default and SLOW experiments compare correctly through 498, then fail
update 499 with error 82 at actual relative field 500. The denser crowd
change still requires more preparation/cache work than its deadline permits.
`cold-deadline-validation.json` records this failed 521-update request. It
is not promoted. The non-advanced 498-update diagnostic is the latest
verified download. Whole-bout pacing remains unverified: the aligned
reference reaches fight-over at 979, and opponent poses 3/2 and later Mac
count/referee descriptors also remain to be integrated.

The verified 498-update mode is reproducible with:

```sh
python3 -B tools/probe_128k_handoff_stream.py \
  --assets build/128k-current/cropped --match 11 --round 2 \
  --verify-all-frames --prepare-opening-mac --common-first --scan-opening-fight \
  --opening-reference build/128k-current/sandman-aligned-bout-reference \
  --check-opening-update --check-packed-tables --direct-tables \
  --prepare-opening-update --flash-table-directory --check-scheduled-pose \
  --reuse-pose-rows --stream-pose-record --prefetch-pose-record \
  --verify-first-pose-request --verify-second-pose-request --verify-live-crowd \
  --verify-gameplay-updates 498 --out build/128k-current/sandman-count --port 19203
```

Use a distinct output directory/port and `--sd-preset SLOW` for the second
verification run. Do not run two builders against the same output directory.
The experimental failed request uses `--verify-gameplay-updates 521` and
`--advance-gameplay`. Entry alignment data and all shorter core/HUD trace
prefixes are retained in the complete aligned reference; duplicate shorter
capture directories were removed. The 431 milestone timing reports remain
as `sandman-431-validation.json` and `sandman-431-slow-validation.json`.

## Complete aligned neutral bout and exact crowd cache — 2026-11-23

The current diagnostic is the single padded
`build/128k-current/PUNCHOUT-128K-SANDMAN-DIAGNOSTIC.UZE`, SHA-256
`0d44229806d1225c46502292ebe0e28b101d6a4c39a59edb72258e9fec0564bc`.
It needs 131,072 bytes of SPI RAM. Its 274,944-byte file consists of a
512-byte header, a 61,440-byte padded program area and a 212,992-byte
concatenated dependency. No separate runtime data file is required.
The program occupies 61,186 bytes, leaving 254 bytes; static data is 42
bytes plus 2,620 bytes BSS. EEPROM functions are absent from the linked ELF.

This is a complete **neutral-input Sandman round-two pacing diagnostic**,
ending at the native fight-over core state. It does not implement a complete
128-KiB playable campaign or a results-screen transition. Normal and SLOW
SD use the identical cartridge. The first fight frame and live HUD/crowd
handoff remain on field 469, and all 116 entrance buffer/palette commits
meet their deadlines. All 979 gameplay updates retain a one-field cadence.
The reference's eight extra publication fields at updates 499, 503, 510,
513, 515, 519, 522 and 529 are eliminated without changing game-core states.

The runtime checks compare the first nine core/HUD states separately,
then 970 full 1,172-byte core states through update 979. Updates 10..978
also compare 969 complete HUD frames, crowd strips and Mac/referee command
frames, plus 147,288 opponent rows. Update 979 is fight-over and skips the
renderer, as in the reference. Earlier checks validate the opening fight
frame and the two initial pose publications/scanouts. The added 240 crowd
fixtures cover eight poses, ten heights and three horizontal positions,
including cache hits, directory misses, off-center fallback and restoration.
Uncached synthetic cases may still take two fields; the live neutral bout
has no missed gameplay fields.

The storage changes are limited to the diagnostic controller:

- `compact_crowd_cache.py` stores exact encoded native crowd composites.
  The main 12,288-byte packet at 101,888 replaces packed common data after
  its final use. The packed fight begins after that reclaimed span and
  remains intact. Two more composites at 122,880 consume 1,536 bytes.
- The literal-only packed reader retains both 256-byte header/selector
  pages and direct VM tables. It rejects unprepared reads with error 30,
  zeroes the output and touches no page-cache storage. Removing the unused
  fallback recovers 18 static SRAM bytes and avoids its deep stack path.
  Existing modes retain their general fallback. A linked 68-case reader
  test checks the header boundary, table boundaries, invalid reads and
  write guards; GCC shared stack helpers and SPI are modeled in that test.
- Pose 4 retires after its last request at 465. A compressed 14-block
  record reuses its 12,416-byte-address slot for pose 3 and a shared pool
  of 92 novel native rows. Pose 2's 280-byte metadata and the original
  256-byte speech graphic fit in a separate packet at 24,576. Both poses
  are verified ready at 521, ahead of requests 522/529.
- Thirty later Mac/referee poses share overlapping descriptor sequences.
  Three 1,930-byte planes plus a directory fit in a 6,144-byte packet at
  124,416, below the blank opponent row at 130,560. Pointer planes are
  rebuilt from the diagnostic ELF's row symbols. Mac clipping and the
  blinking count-speech overlay follow the native count phase.
- Removing only unreachable leading NOPs from generated Mac delay ladders
  saves 356 flash bytes. The linked test compares every one of the 1,133
  row routines with the shipping ELF, across three color bindings: 3,399
  exact pixel/ABI cases, each still 77 cycles (80 including ICALL).

Independent cartridge tests decode all 27 composites and compare 207,360
native RGB pixels; check both pooled opponent poses; verify 2,106 late
Mac/referee rows, the 423 fall-packet rows and 122 initial relocated rows;
and preserve the palette/encode/blend checks (107/8,352/9,002 cases).
`neutral-bout-validation.json` checks the exact ELF/UZE hashes, both runtime
reports, both complete-bout audits, component reports, padding, CRC,
128-KiB hint and absence of runtime sidecars before copying the download.

Reproduce each runtime from the existing aligned reference and cropped
asset cache:

```sh
python3 -B tools/probe_128k_handoff_stream.py \
  --assets build/128k-current/cropped --match 11 --round 2 \
  --verify-all-frames --prepare-opening-mac --common-first --scan-opening-fight \
  --opening-reference build/128k-current/sandman-aligned-bout-reference \
  --check-opening-update --check-packed-tables --direct-tables \
  --prepare-opening-update --flash-table-directory --check-scheduled-pose \
  --reuse-pose-rows --stream-pose-record --prefetch-pose-record \
  --verify-first-pose-request --verify-second-pose-request --verify-live-crowd \
  --verify-gameplay-updates 979 --cache-crowd \
  --out build/128k-current/neutral-bout --port 19213
```

For SLOW SD, use `--out build/128k-current/neutral-bout-slow --port 19217
--sd-preset SLOW`. Each output directory must have only one builder at a
time. Run the linked component tests against `neutral-bout`: the palette,
compact encoder/blender, initial Mac relocation, fall Mac packet (2,560
bytes with a 23,040-byte tail), all Mac row routines, compact crowd cache
(`--late-bout`), late neutral-bout records and literal fight reader. Then
`python3 -B tools/report_128k_neutral_bout.py` audits both presets with
`--require-complete`, validates the component reports and copies only the
padded UZE as the download. `audit_128k_bout_pacing.py` still fails bounded
older builds rather than treating them as complete-bout evidence.

Next work is a general residency controller, player-input branches and
other opponents/rounds. This diagnostic's scheduled slot retirement is
specific to the aligned neutral trace. Keep the 256-KiB shipping release
unchanged until full playable coverage exists; its 39 release checks pass.

## Physical defensive inputs and direct selectors — 2026-11-23

Latest single-file diagnostic:
`build/128k-current/defensive-delivery/PORASTER.UZE`, SHA-256
`3d59291ee7843ae79dec213ba7a8565b942133b75bf5c6cad2e4deacfb9e94ee`.
Copy this UZE alone to the SD root and retain its `PORASTER.UZE` filename,
which the diagnostic loader uses in `FS_Find`. The older descriptive UZE
download names need renaming for physical SD use. The file is still padded
and contains all asset/data payload through packrom `dependency=`; it
requires no external data or EEPROM file.

This build uses 61,168 program bytes (272 free), 42 data bytes, 2,620 BSS
bytes and exactly two SPI RAM banks. The padded UZE is 274,944 bytes,
including its 212,992-byte dependency. The 256-KiB shipping release has not
changed; its existing 39 checks still pass.

The same UZE passes ten 979-update bouts: neutral, left dodge, right dodge,
guard and duck, each with normal and SLOW SD. These are **four early
defensive sequences followed through fight-over**, not arbitrary-input or
complete-game certification. Every run preserves the field-469 live
handoff and graphics, all 116 entrance commits, 979 core states, 978 HUD
frames, 969 extended crowd/Mac frames and 147,288 opponent rows. All 240
crowd fixtures pass on each run. Live publication misses are zero, and
all stack guards remain 84 bytes. Uncached synthetic crowd cases can still
take two fields.

The physical sequences use the existing native two-poll input protocol:

| Case | Physical events, by logical update | Observed defensive frames |
| --- | --- | --- |
| Left dodge | 20: left; 28: release | Mac 5, updates 22..55, x = -18 |
| Right dodge | 20: right; 28: release | Mac 6, updates 22..56, x = +18 |
| Guard | 20: down; 28: release | Mac 82/83, updates 22..36 |
| Duck | 20: down; 24: release; 26: down; 34: release | Mac 82/83/7, updates 22..52 |

`capture_sandman_input_cases.py` generates each reference against the
untouched shipping cartridge, aligning the pre-update state once, then
using physical `SET_INPUT` only. Core snapshots, HUD and pose/motion traces
are retained in `defensive-references/`. There are no per-update core-state
corrections. The input scripts remain host test fixtures; they are not
baked into the cartridge. The verifier checks that every case builds the
same ROM hash as the neutral diagnostic.

The first comparison exposed an input-polling difference: sampling after
the field wait made events reach the compact core one update before the
shipping loop. `--defensive-mac` samples before the wait instead. All 979
core states now match each reference, including input history and pressed/
released bits, with the physical events applied at identical test boundaries.

Seven native Mac descriptor records (5/6/7/9/82/83/84, 403 rows) occupy
1,094 bytes at SPI 94,261..95,354, just below the packed fight. The native
origins fit five bits after subtracting 72; the two PM pointer planes stay
byte-addressable and are relocated against the new ELF. The directory
uses eight slots, including a zero hole for the independently retained
pose 8. Origins expand backward in scratch before native Mac publication.
This reclaims an unused tail of the packed crowd source; the compositor
uses its separately staged native crowd data. The packet is outside the
12-KiB crowd-cache overwrite and is checked both at handoff and update 476.
The four live cases exercise 5/6/7/82/83; preparing 9/84 does not certify
their other gameplay branches.

The selector no longer traverses the general packed reader: it reads the
literal 256-byte selector directly in bank one. This mode makes the packed
reader VM-only and preserves the invalid-read error-30/zero-output guard.
The linked `test_vm_selector_reads.py` checks all 256 native selectors and
56 valid/invalid VM reads through the actual `PO_TableByte` caller. The
small AVR test interpreter gained ASR support for the linked binary search;
the selector test reserves its one-byte stack frame and models SPI.
`test_defensive_mac_packet.py` checks every packed origin and all 403
relocated descriptor rows against native artwork. The original palette,
encoder/blender, Mac timing, initial/fall/late Mac packets, pooled opponent
poses and 207,360 cached RGB-pixel checks also pass. Despite the new renderer
support, there are 18 more free flash bytes than in the prior neutral UZE.

Build the existing complete-bout command above with `--defensive-mac` and
`--out build/128k-current/defensive-mac --port 19233`. Its SLOW counterpart
uses `defensive-mac-slow`, port 19237 and `--sd-preset SLOW`. Capture and
replay the physical cases with:

```sh
python3 -B tools/capture_sandman_input_cases.py --port 19223
python3 -B tools/verify_sandman_defensive_inputs.py --port 19243
python3 -B tools/verify_sandman_defensive_inputs.py --port 19253 \
  --out build/128k-current/defensive-input-slow-a --sd-preset SLOW
```

Separate disjoint `--cases` groups can run concurrently with distinct
output directories and ports. Each helper owns and closes its private
emulator. Input output directories are reused between cases; the individual
JSON results are saved in the parent directory. Build flags/reference paths
and physical events are validated before execution.

After the ten component checks, run
`python3 -B tools/report_128k_neutral_bout.py --defensive-inputs`. It validates
all ten bouts, runs each complete-bout audit with the saved timing report,
checks exact ELF/UZE hashes, padding, CRC, 128-KiB hint and EEPROM absence,
then copies `defensive-delivery/PORASTER.UZE`. It also boots that exact file
on SLOW SD from a directory initially containing only the UZE and checks
field 469 and the opening HUD. CUEX's generated `coderom.bin` is moved back
to the test build directory; it is emulator output, not a runtime dependency.
The manifest is `build/128k-current/defensive-mac-validation.json`.

Next input coverage begins with a physical left-body punch at update 20:
the untouched shipping trace requests Mac pose 12 at 22 and opponent pose
8 at 34, beyond this renderer's current resident set. The 80-update capture
is retained in `defensive-reference/`, with the explicit gap recorded in
`defensive-input-next-gap.json`. Punches, late defenses across scheduled
slot retirement, get-ups, other opponents/rounds and result screens remain.

`crowd-sharing-budget.json` records a possible next memory saving: the 27
cached keys contain only 21 distinct complete composites. A combined shared
packet would pad to 10,240 bytes instead of the current 13,824, freeing
3,584 SPI bytes for punch descriptors and pose residency. No payload or
runtime change for that proposal has been applied. Whole-composite sharing
budgets better here than a row dictionary and needs no new row format.

## Shared crowd strips and the first left-body punch — 2026-11-23

Latest download: `build/128k-current/punching-delivery/PORASTER.UZE`, SHA-256
`4658ae0f23e631bee0b192664db488daeb1d2b7a1db425e3c04b962d22ea15d9`.
Copy this file alone to the SD root, retaining the `PORASTER.UZE` filename.
It is one padded UZE with a concatenated packrom `dependency=` payload:
271,360 total bytes, 61,110 program bytes (330 free), 209,408 dependency
bytes, 42 data and 2,620 BSS bytes. The SPI capacity hint remains two
64-KiB banks. No EEPROM code/data or runtime sidecars are required.

The same cartridge now passes twelve complete Sandman round-two replays:
neutral, left dodge, right dodge, guard, duck, and one early left-body punch,
each with normal and SLOW SD. The first five end after 979 native updates;
the punch changes the fight and ends after 1,004. All 11,798 core states,
11,786 HUD frames, 11,678 extended crowd/Mac frames and 1,775,056 opponent
rows match their respective native references. Every replay preserves the
field-469 live handoff and all 116 entrance commits, with no missed live
fields and an 81-byte untouched stack guard. Each also passes 270 crowd
fixtures, now including reaction pose 8. Some synthetic cold fallback
fixtures still require two fields; the live bouts have zero misses.

The new physical script presses left-body at update 20 and releases at 28.
It first requests Mac pose 12 at update 22 and opponent reaction 8 at 34.
The completed display at update 40 matches the shipping screenshot exactly
on both SD presets: 620 by 456 pixels, 282,720 RGB pixels compared, RGB
SHA-256 `2199d36de7a4de669867fa22e585c1314e3fe77e11a5a57b311f2c03cab4f58e`.
Core snapshots, live HUD, crowd, Mac descriptors and opponent rows are
checked throughout the changed bout, including knockdown and fight-over.
The eight old shipping publication stalls move to updates 524, 528, 535,
538, 540, 544, 547 and 554 in this reference. All are eliminated here.

`compact_crowd_cache.shared_packet()` applies the previous sharing budget:
27 keys point to 21 unique complete strips in one 10,240-byte packet at
101,888..112,127. The 936-byte directory and native 32-row strip encoding
stay unchanged; six keys share identical encoded strips. Compared with the
former 12,288-byte main packet and 1,536-byte extra packet, this frees 3,584
SPI bytes without adding per-row decode work. The component test compares
all 207,360 cached RGB pixels and checks unique/aliased range boundaries.

The recovered space holds a split native reaction record. Its 420 direct
row-command bytes and first 50 novel rows occupy 2,020 bytes at 112,128;
the remaining 40 novel rows occupy 1,280 bytes at 122,880. Commands retain
the native bank flags and reuse anchor rows at 35,840 where possible.
The two pieces total 3,300 bytes, leaving 284 bytes in those recovered
regions. The live fallback blender reads pose-8 commands directly instead
of using the earlier index/origin window; its temporary descriptor lies
outside both the crowd LUT and row bounds. Synthetic off-center/low poses
exercise this path as well as the usual cached live cases.

`punching_assets.mac_packet()` packs six native Mac poses
1/12/23/25/29/95, 382 descriptor rows, into 1,136 bytes padded to 1,280.
It uses the existing five-bit origin format and a sparse 32-entry directory
at 25,600..26,879, before audio at 27,122. PM pointers are relocated against
the candidate's own ELF. Native action/connection timers select each frame;
the test's physical event list is not compiled into the game.

The first 2,560 bytes of the asset prefix contain the Mac packet and
reaction tail. They are preloaded for the entrance, then copied in ten
256-byte chunks during the existing SD wait work, before their first live
requests. No extra SD transactions are added. The same prefix holds the
unchanged 1,172-byte captured entry snapshot at physical SPI 104,448 and
the reaction prefix at 112,128. Restoring the raw entry from SPI replaces
the former flash initializer and its decoder, providing enough flash for
the new rendering paths. The snapshot is restored once before the opening
update, prepared on field 466; subsequent updates run the real core.

The punch delays later pose requests by 25 updates. Pose-4 preparation now
starts when the core enters knockdown, after retained pose 17 retires;
late pooled-pose loading waits until pose 4 is no longer displayed. Each
slot's readiness check applies to its own active load, allowing another
resident slot to render safely during that work. Invalid requests still
fail rather than displaying stale graphics. The shared runtime has a
1,200-update maximum and exits on the core's actual fight-over state.
Derived lifetime labels in reports follow the native trace; they do not
change measured replay results or substitute state into the runtime.

Rebuild the complete-bout command above with `--verify-gameplay-updates
1200 --cache-crowd --punching` and output `build/128k-current/punching`
on port 19213. Its SLOW counterpart uses `punching-slow`, port 19217 and
`--sd-preset SLOW`. `--punching` includes the earlier defensive support.
Capture/replay the physical inputs with:

```sh
python3 -B tools/capture_sandman_input_cases.py --cases body --port 19223
python3 -B tools/verify_sandman_defensive_inputs.py --punching \
  --out build/128k-current/punching-regression-a --port 19253
python3 -B tools/verify_sandman_defensive_inputs.py --punching \
  --out build/128k-current/punching-input-slow --port 19257 --sd-preset SLOW
```

The replay helper defaults to all five physical scripts in this mode.
Disjoint `--cases` groups may use separate output directories/ports;
never run two builders in one output directory. All reports must bind
the same UZE hash. The native reference aligns entry state once, then
uses physical input only. Its normal fight-over trace is not modified
to remove the shipping display stalls.

Run the eleven linked/cartridge component checks against `punching`:
palette decode, compact encoder/blender, initial Mac relocation, fall Mac
packet (`--packet-bytes 2560 --tail-bytes 19456`), Mac row timing, crowd
cache (`--shared`), late records (`--shared`), VM/selector reads, defensive
Mac packet and punching assets. `test_punch_frame.py` checks the normal
and SLOW body runs against the shipping screenshot. Publication uses
`python3 -B tools/report_128k_neutral_bout.py --punching`; the retained
normal/SLOW body raster reports are in `punching-body` and
`punching-input-slow`. For a fresh reproduction, replay `--cases body`
into those directories and run the raster test on each.

`punching-validation.json` binds the exact ELF/UZE hashes, all twelve
complete-bout audits, component and raster reports, CRC, erased program
padding, 128-KiB hint and EEPROM absence. It publishes only
`punching-delivery/PORASTER.UZE` and boots that exact file from a directory
initially containing only the UZE, using SLOW SD, checking field 469 and
the opening HUD. Emulator-created dumps are moved to the test directory.
The generalized pacing auditor still rejects the older bounded 521-update
build, retaining explicit pose/Mac coverage and deadline checks.

This is an early left-body-punch milestone, not a complete playable
128-KiB release. Arbitrary/repeated punches, head/right/star punches,
late defenses, get-ups, other opponents/rounds and campaign/result flow
remain to be covered. The earlier defensive delivery remains a rollback.
The 256-KiB shipping cartridge is unchanged at SHA-256
`fa2d83f69b6ab05a23ad569054bdb5a2f073e0934dba4040033298bc6e62c2e1`
and passes all 39 existing release checks.

## Expanded punches and reclaiming packed sprite storage — 2026-12-08

The verified download `other-punch-delivery/PORASTER.UZE` has SHA-256
`2d671ebe81182c5773c7d42501fd1130b0168711e37c77f6d381bb6df1ba6f31`,
61,176 program bytes (264 free), and a 209,408-byte concatenated dependency.
The padded file is 271,360 bytes and retains the two-bank SPI hint. The
twenty normal/SLOW bouts pass: neutral, four early defenses, left/right
body, left/right head, and star. They end after 979/1,004/1,010/1,023 native
updates according to input. All 19,892 core states, 19,872 HUD frames,
19,692 crowd/Mac frames and 2,993,184 opponent rows match. Every run has
field-469 handoff, all 116 entrance commits, no missed live fields and a
79-byte untouched stack guard. All ten punch screenshots match 282,720 RGB
pixels each. Each run passes 270 crowd fixtures; cold synthetic misses can
still take two fields. All eleven component checks and twenty pacing audits
pass, and the older bounded 521-update build still fails certification.
The exact delivery boots on SLOW SD with only the UZE in its folder.

In VM-only mode the compressed sprite payload is never read. Direct
header/selector reads and the literal VM table tail still need protection.
`pack_assets` now overlays native rendering data into unused sprite bytes
before the existing sector stream. The original placement, sector count,
SD timing and entry handoff remain unchanged. These ranges are persistent
fight storage rather than a second copy made during gameplay:

| Physical SPI range | Contents |
| --- | --- |
| 46,080..53,772 | Native crowd header, profiles, pixels and LUT data |
| 54,016..55,191 | Ten exact head/star recoil crowd strips |
| 60,000..63,455 | Mac descriptor directory and shared row planes |
| 63,584..64,095 | Native timer/connection frame selections and star miss x |
| 65,536..70,435 | Reaction 7 commands and complete native pixels |
| 70,436..75,335 | Reaction 8 commands and complete native pixels |
| 75,336..80,235 | Star reaction 26 commands and native pixels |
| 80,236..85,135 | Pose 4 commands and native pixels |

The literal VM table tail starts at 88,047. The header and selector remain
in the high-bank span around 97,975. The VM-only packed reader keeps its
invalid-read error-30 guard; all selector and valid/invalid linked reads
are tested. Do not enable generic sprite reads against the overlaid data.
Native crowd addresses in the compositor now point to its bank-zero copy;
the existing upload at 114,688 is retained as a checked intermediate.

Mac records share identical row data even when their top position differs.
The directory keeps each native top/height; PM pointers relocate against
the current ELF. Five-bit origins remain unchanged. The 3,456-byte packet
prepares 4,731 rows covering body/head windups, connections and recoveries,
star animation and native star-miss frames. Data-driven selections reproduce
shipping timers and combo-dependent recovery; they do not contain the test
input events. Full reaction records use 140 three-byte commands and 4,480
pixel bytes each, with native bank flags.

Pose 4 appears early in head/star attacks as well as the later count, so
it cannot wait for the former KO decode. Its permanent record removes
that job. The crowd cache can load after the fall packet is staged, while
pose 17 remains live in its own slot. Late pooled poses start at core
knockdown. This separates the art's actual lifetime from fixed neutral
update numbers. Head/star recoil also reaches the crowd much earlier than
neutral play: cache pose 7 at centered tops 60..63, and pose 26 at odd tops
51..61 with x = top - 54. The strips use the existing native encoding and
fallback path for other coordinates. No live deadline is relaxed.

Physical fixtures press each punch at update 20 and release at 28. The
SET_INPUT masks are 1/2 for left/right body, 17/18 for left/right head,
and 8 for star.
The native references end after 1,004 body, 1,010 head and 1,023 star updates.
The initial entry is aligned once; later core states are never corrected.
All replay modes compile the same 1,200-update maximum and exit on actual
fight-over. `verify_sandman_other_punches.py --cases ... --out ... --port ...`
saves per-case evidence; add `--sd-preset SLOW` for the other preset. Use
one builder per output directory. `test_punch_frame.py --reference ...`
checks the complete captured display at update 40 for every punch case.

`report_128k_other_punches.py` requires neutral and all nine physical cases
on both presets, all eleven exact ELF/cartridge component reports, complete
pacing audits, ten pixel-exact punch screenshots, erased program padding,
CRC, capacity hint and no allocated EEPROM. Only then does it publish
`other-punch-delivery/PORASTER.UZE` and boot that exact file on SLOW SD from
a directory containing only the UZE. No runtime sidecars are distributed.
The manifest is `other-punch-validation.json`. Previous verified deliveries
remain rollback artifacts. This milestone covers early Sandman round-two
input scripts; it does not certify arbitrary repeats, other rounds/foes,
get-ups, results or full campaign play.


## All-roster resident triplet components — 2026-12-09

The active goal is complete 128-KiB gameplay. This milestone proves resident
storage and individual AVR components; it is not a new playable release.
The verified Sandman `other-punch-delivery/PORASTER.UZE` is unchanged.

Every fighter's native RGB rows are encoded into 22 bytes: twenty-one
triplet codes, followed by the final RGB pixel XORed with the floor color.
Code zero maps to three floor pixels. This makes both ends of a blank row
zero, recovering byte-overlap sharing that a raw final RGB byte prevented.
Small shifts through blue padding preserve native pixel coordinates.
Three RGB lookup pages replace the old palette and part of the command
array at SRAM 0x100/0x200/0x300. A contiguous 36-code run is shared with the
upper crowd's third color column. The host verifies every crowd profile
and both native X clamps; fixed-position count/victory fonts are also
checked against their actual serialized commands.

`tools/build_triplet_atlas.py` creates fourteen intermediate 131,072-byte
fight images. They include native common/Mac/audio data, the ring, every
opponent pose and font row, relocated VM tables/selectors, native crowd
profiles/initializer, two 2,624-byte crowd buffers, an 8,192-byte crowd
cache, two 1,024-byte command buffers and a 448-byte decoded-pose cache.
Sandman is largest at 127,717 occupied bytes, leaving 3,355. The program
and intro phases are separate remaining constraints. No intermediate
image is a runtime sidecar or download.

`resident_generate()` in `tools/generate_triplet_pixels.py` uses six GPRs
as a source-byte FIFO. Two SPI transactions fetch the next opponent and
Mac three-byte commands from tables 512 bytes apart. GPIOR0/1 hold the
opponent address and GPIOR2 holds Mac X; the other three bytes use SRAM.
The last sprite byte needs only an XOR and store. All four original mixer
clears and 44 scheduled clears remain. The 1,523-clock schedule replaces
the native 1,519-clock block plus separate black/CS cleanup. Pixel OUTs and
the black OUT at 1,521 match exactly. Mac entries remain 77 clocks plus
three for ICALL. No shortened blitter is used.

`src/TripletPose.c` decodes compact metadata from resident SPI into
interleaved commands in `po_lines`. Its input cache and reader state reuse
64 bytes at `po_ring_lookup` and ten at `po_ring_lookup+288`, respectively. Both are
compositor scratch that survives the raster. A changed epoch invalidates
the whole decode. `src/TripletPublish.c` clips and bulk-writes the hidden
opponent or Mac table, using short repeated blank spans. It preserves the
opponent row-80 seed and Mac's row-190 hide boundary. A caller may publish
its front pointer only once both components are complete; failed scratch
must be regenerated after an interruption.

The bound report is `build/128k-triplet-prototype-validation.json`:

- All fourteen fight images and 71,339 native asset rows pass storage,
  color/profile and geometry reconstruction.
- The assembled scanline passes 256 randomized trials covering all codes,
  exact pixels/clears, SRAM guards, preserved registers and SPI deadlines.
- The linked decoder passes 539 poses/69,883 rows and 85 interruption cases.
- Publication passes 1,458 fixtures and 13 interrupted writes, with the
  original front buffer preserved.
- The combined decoder/publisher uses the actual AVR SPI library for all
  poses. All 81,928 resulting rows match native graphics. SPI IN latency
  is at least 17 clocks; OUT spacing is at least 18. Maximum opponent
  decode/publication cost is 44,971 clocks, excluding other game work.

Reproduce by running the atlas builder, the profile analyzer, all four
`test_triplet_{scanline,pose,publish,pipeline}.py` tests, then
`tools/report_triplet_prototype.py`. The reporter binds source/ELF/image
hashes and rejects missing cache/front buffers or stale component inputs.
It explicitly records that runtime integration, the field-469 handoff,
whole-bout pacing and complete campaign play are unverified.

Integration must still replace the hidden first-row decoder and HSYNC
metadata prefix, adapt the native crowd compositor to triplet rows, load
Mac planes and font overrides, pair HUD/crowd/command publication, and fit
the complete program in 60 KiB. Intros/scenes must use only banks 0/1 and
retain their original field schedule. Then repeat full display and bout
checks and exercise all opponents, rounds, get-ups and results. Packaging
remains one padded UZE using packrom `dependency=`, with no EEPROM or
external runtime data files. The shipping check-only publication still
passes all 39 checks; neither verified cartridge was changed.


## Complete triplet raster verification — 2026-12-09

The complete video-mode subroutine now passes with C preparation connected
in an isolated AVR ELF harness. `tools/triplet_video.py` transforms the
shipping raster/mixer sources, including mutable palette runs, hidden
row-80 decoding, initial next-row metadata, bank-1 crowd scanout and the
HSYNC prefix. All hidden work stays in its original line, with 357 idle
clocks left. The redundant initial palette copy becomes its original
233-clock delay; the upper palette restores once after the hidden seed.
Trimming 178 unreachable Mac NOPs saves 356 bytes. Raster plus mixer
assembly grows only 12 bytes; every Mac entry still takes 77 clocks.
This does not establish the complete C program's flash fit.

`tools/test_triplet_video.py` compares 58 complete rendered-field fixtures
across all fourteen opponents and every crowd profile. Each new fixture
runs the actual C pose decoder and both command publishers with the actual
SPI library, checks the previous front and crowd lookup colors, then swaps
to the new front and runs the complete raster and native mixer. All
2,683,776 video writes match native values/timestamps. Sync edges and audio
writes also match, with varied APU state, real Mac blitters and native
clipping/hide cases. Both video subroutines take 352,833 clocks; this is
video work, not a complete hardware field or bout measurement. SRAM writes
are guarded. `test_triplet_mac.py` separately checks all 1,133 entries and
3,399 color cases against the shipping ELF, including ABI and exact timing.

Integration exposed an unsafe scratch assumption: storage+211 belonged to
an older layout and overlaps crowd RGB cells at shipping's 0xB38 storage
address. Both C helpers now derive scratch from the actual palette-page
alias: input/blank at `po_ring_lookup` (0xC00 currently), reader/seed at
`po_ring_lookup+288` (0xD20). Component tests use the current native SRAM
position and were rerun. `src/triplet_layout.ld` checks the reserved pages,
storage offset, scratch bounds and data/BSS separation. Six link fixtures
cover native and boundary layouts plus three rejected overlap cases.
Physical SRAM offsets avoid section-relative comparison behavior in this
AVR linker. No EEPROM data is allocated.

The aggregate reporter now binds these full-raster and linker checks in
addition to the earlier storage, palette, pose and publication proofs.
There is still no new runnable full-game UZE: hardware-emulator capture,
live HUD/crowd/main-loop integration, two-bank intros/scene loading,
field-469 handoff, whole-bout pacing and complete campaign tests remain.
The shipping and verified Sandman downloads remain unchanged.
