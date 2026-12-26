# Live foreground selection (v62)

The native foreground source now has an exact semantic resolver. A host
frontend calls it from the real core's A644 display hook, using working OAM
before the later C890 calls mutate it. All fourteen opponents pass the two
512-field ROM input replays: 14,336 fields, 2,064,384 foreground scanlines.
Pixels and their source positions match the original displayed sprite
composition at the existing port palette. Gameplay fields, early/working OAM,
hardware-height/bank mirrors, and Mac's 211-byte nametable shadow also match.

This is not an AVR game frontend or a release. NativeVideo_Working/Present
remain host integration hooks in these tests. Final Mac/referee/background
priority composition, crowd/HUD, palette animation, original field-469 clock,
whole-bout pacing, full-target flash/SRAM fit, and preparation deadlines are
not established. The shipped `.uze` is unchanged.

## Keys from live OAM

`PO_NativeForeground_Key` produces a caller-owned key directly from original
OAM. It uses all port sprites 3–63, with the original active-Y/X conditions,
bank/tile-half selection, row phases and flips. It checks the original
16-bit `sprite_y+1` boundary, including Y=255 without wrapping to zero.
There is no frame number, captured snapshot, legacy pose ID or input history.

The first bytes contain horizontal anchor X and a vertical phase shift. The
remaining bytes contain sprite count, exact clipping at X=16/240, then four
bytes per sprite in OAM order: bank, tile, packed phase/flip/palette, relative X.
Only source-pixel selection discards priority bit 5. The existing original
priority-bearing foreground key is retained for subsequent Mac/referee
composition; this source resolver does not establish that composition.

For an entry with phase p and flip sign s (+1 normally, -1 vertically flipped),
its row is p+s*fineY modulo eight. Choose shift=s*p from the first entry,
replace each entry's phase with p-s*shift, and query fine=(fineY+shift)&7.
The pattern rows are unchanged. Normalizing both translation and this common
phase reduces the Sandman catalog from 317 keys/15,028 bytes to 95 keys/4,464
bytes. X clipping remains in the compared key to prevent edge aliases.

`NativeForegroundKey.s` implements the public API entirely in assembly:
426 flash bytes, eleven saved-register bytes, no frame or static workspace.
The portable C function is an independent reference; rename only its
definition to `PO_NativeForeground_KeyReference` when linking the assembly.
The caller must supply up to 249 scratch bytes. That caller allocation has
not been placed in the full 4 KiB game memory layout yet.

Both compiler fixtures pass 4,467 AVR/C/host/semantic differentials, including
1,888 original-display cases, full 61-sprite outputs, every attribute value,
both heights, fine phases, clipped edges, insufficient capacities and null/
malformed inputs. Destination guards, OAM, r1, callee-saved registers and SP
are checked. Total nonempty clocks are 11,300,778 in assembly versus
17,116,236 (GCC 7) / 16,902,165 (GCC 16) in C; maxima are 5,896 versus
9,450/9,100 clocks. These mixes include intentionally extreme fuzz cases.

## FG62 resolver and allocated data

`build_native_foreground_index.py` compiles 1,605 normalized keys across the
fourteen images. Each key has up to eight fine-row source/relative-origin
plans. The compiler independently renders the original CHR pattern rows and
verifies placement for every observed absolute-X input. All eight fine rows
of each stored key are compiled directly from CHR where possible, rather
than choosing an originating capture as a runtime exemplar.

The FG62 stream has a 24-byte header, power-of-two hash heads, exact key
entries with bounded collision chains, and deduplicated bit-packed vectors.
The hash only chooses a bucket: the complete semantic key must match. Origins
and IDs are losslessly decoded. Unknown keys/fines/unsupported placements
return no selection; they never silently select a nearby or neutral pose.
Unobserved sprite combinations still require independent ROM/fuzz coverage;
the current catalog is not proof of complete future gameplay coverage.

Source availability alone did not guarantee legal raster placement. Seven
Macho Man rows needed another exact blue-padding alignment. Completing
unobserved fine rows also added 27 Bull I and 3 Bull II records. All 37 new
IDs append to the v61 pool, adding 398 bytes across separately loaded images.
Every old ID/22-byte record remains identical; the RGB tables are unchanged.

`allocate_native_foreground_index.py` produces
`build/native-foreground-allocated-v62`: fourteen 131,072-byte candidates.
It replaces the derived whole-pose descriptor programs with FG62 indexes.
Those whole-pose programs cannot represent all live compositions and are no
longer the proposed source selector. All pixel records, complete original
opponent ROM banks, Mac/referee glyphs, ring/crowd, seed, sound and PCM/music
are retained byte-exactly. NR52 is relocated as needed, preserving its entire
logical stream and font/source operands. TR47 packets stay one bank-contained
segment. The worst image is Sandman with 4,670 bytes free, up from 1,308.

The explicit FG62 directory is at EXTRA+32. PN52/PT52/NR52/NV51/SC57 remain
otherwise compatible with the component readers. Legacy pose count and
descriptor pointer are cleared: these are FG62-only frontend candidates,
and cannot be installed in the legacy campaign renderer. No runtime
sidecar or external frame schedule is introduced.

`PunchOutNativeForegroundIndex.c` implements actual SPI lookup/validation.
State occupies 22 AVR bytes, with no new static SRAM. The lookup is still C
and must be optimized/converted for the performance objective. Epoch/IO and
format errors leave output unchanged; an interrupted query is not retried
against potentially overwritten scratch. This detection is not a proof of
IRQ/SPI admission or field deadlines.

Both compiler fixtures pass 52,074 host queries, 29,408 source-pixel/placement
checks, 27 injected transfer faults, 12 malformed headers and 256 strict
unknown keys. Actual completed-transfer SPI execution covers 2,319 queries
over all fourteen allocated images, without writes; minimum receive lead is
17 clocks. Lookup maxima are 23,791/21,720 clocks and observed stack peaks
110/93 bytes. The isolated GCC 7 test links 2,626 text bytes, including SPI and
test roots; it is not a full-target flash delta. State/key storage and nested
main/IRQ stack still need a real memory budget.

The unchanged v60 assembly descriptor additionally passes all 38,563 current
record IDs on the v62 allocations, plus its synthetic/fallback/fault cases.

## Assembly event partition for the next optimization

`PO_NativeForeground_Events` marks Y=80 and each contributing sprite's start,
8x16 tile-half transition, and end. Between marked rows the complete normalized
key, anchor and phase shift are constant; only the queried fine row advances.
Thus one vector lookup can serve each interval instead of one lookup per line.

`NativeForegroundEvents.s` is 164 bytes, saves two registers, uses a caller's
18-byte event mask and no static SRAM/SPI. Both compiler tests pass 4,065
AVR/C cases, including all 256 sprite Ys, crop boundaries, both heights,
random OAM, 472 original-display cases, and invalid inputs. Host partition
checks cover 1,640,160 rows including all 7,806 captured display snapshots.
There are 221,613 weighted intervals in the corpus, compared with 2,064,384
per-scanline calls, averaging 15.46 and at most 23 intervals per field.

The event generator is implemented and tested. Vector reuse is NOT wired
into the frontend, and these counts are potential work reduction, not a
measured whole-game speed improvement. The host integration still makes a
lookup per scanline to check correctness. Assembly lookup/vector decoding,
event-driven preparation, cross-field exact reuse/prewarming, final glyph
composition and a fresh full-target link are the immediate remaining work.
