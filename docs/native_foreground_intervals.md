# Interval source preparation (v63)

The event partition now drives real source preparation. Each interval builds
one live OAM key, resolves its eight fine rows, and writes the required source
IDs/X positions into the existing 448-byte SPI pose scratch. The following
source-cache/command stages can consume this snapshot after reusing the
preparation workspace. No future frame, input history, atlas pose selection,
or captured-frame schedule enters the operation.

The host core executes this path at A644 over all fourteen opponents and both
bound 512-field input streams. All 14,336 fields / 2,064,384 source scanlines
still match executed-ROM sprite pixels and placement at the existing port
colors. Gameplay fields, working/display OAM and Mac's 211-byte PPU shadow
also remain matched, without mid-bout repair or invincibility.

This is not a released AVR frontend. Final Mac/referee/background priority,
HUD/crowd, palette animation, field-469 hardware timing, whole-bout pacing,
full-target flash/SRAM and actual IRQ/SPI ownership remain open. The replay
uses the same input corpus that built FG62; independent unseen gameplay
coverage is not established. No UZE or allocated asset image changed.

## Eight-row vector API and assembly decoder

`PO_NativeForegroundVector_Find` performs the strict FG62 lookup once and
returns an eight-bit support mask. Results are indexed by original fineY;
the key's normalized phase shift is applied inside the resolver. Unsupported
entries are `{65535,0}`. Unknown keys, no supported placements, malformed data,
IO or interruption leave the entire caller output unchanged. The lookup and
epoch coordination are still C, and full-key equality remains mandatory.

`NativeForegroundVectorDecode.s` decodes the bit-packed payload in assembly.
It supports all ID widths 1–16 and origin widths 0–8, sparse valid masks,
same-ID mode, signed origins, zero/transparent rows, rotated phases and
unsupported placements. It validates the entire payload, including trailing
padding, before a second pass writes any output. There is no local output
array or static SRAM. Its twenty saved bytes plus a private two-byte helper
return address are separate from the caller's lookup buffers.

Only compile `PunchOutNativeForegroundVectorDecode.c` with its public function
renamed to `PO_NativeForegroundVector_DecodeReference`. The matcher calls the
normal symbol and therefore the assembly implementation. The C function is
also the host reference. Existing single-row APIs/sources are unchanged.

Both compiler fixtures pass 4,615 AVR/C decoder differentials, including
explicit truncations of otherwise valid payloads. Host comparison covers
13,008 full-vector queries / 104,064 single-row equivalences. Actual SPI vector
lookup covers 168 queries over all fourteen images, with 27 logical transfer
faults and a minimum completed-read lead of 17 clocks. The decoder's test-mix
cost is 22,921,730 clocks versus 43,524,284 / 41,551,465 in C; its maximum is
6,596 versus 16,816 / 16,176 clocks. These are component mixes, not a frame
speed measurement.

## Private row staging and ownership

`PO_NativeForegroundRows_Fill` consumes stable OAM, one initialized FG62 index
and a naturally aligned workspace of at least 324 bytes:

| Offset | Use |
| --- | --- |
| 0 | 18-byte event mask |
| 18 | Up to 249 bytes of normalized key/header scratch |
| 268 | Eight source selections, 24 bytes on AVR |
| 300 | Up to eight packed output rows, 24 bytes |

It borrows no source-cache hash workspace concurrently. The proposed full
frontend can use `po_lines` before `SourceCache_Begin`, then reuse that same
448-byte workspace after the 432-byte source table has been staged in SPI.
This lifetime has been exercised in isolated preparation; it has not proved
the complete game/IRQ memory layout or nesting stack.

The operation validates SC57's regions, bank containment, match/count and
private staging address, plus its separation from FG62 and the single TR47
packet. It uses the existing kernel read provider and 17-clock writer, with
no new static SRAM or SPI allocation. The prepared table is exactly 144 packed
`{record_id16,command_x8}` entries for Y80–223. Intervals with no foreground
write the existing zero ID; only the needed fine rows must be supported.

The caller owns a six-byte frame token. Fill invalidates it before work and
sets it valid only after completing the table in the admitted epoch. The
consumer must require both Fill success and Ready before using its snapshot.
If admission closes, an epoch changes, or the request fails, private staging
bytes may be partial, but the token prevents consumption. The table is not a
published raster buffer or expanded source cache. This does not solve the
older single-cache write/publication lifetime issue in later stages.

The full ROM-driven host core verifies this API rather than a parallel
per-scanline selector. No game RAM is changed by Present and no working-OAM
pointer is retained for a later raster.

## Actual AVR cost and limits

Both compilers execute 22 selected displayed fields across all fourteen
profiles using assembly keys, events and vector decoding, real SPI reads and
writes. Every field writes exactly 432 private bytes. Whole-image comparisons
prove commands, expanded cache pixels/tags, source assets, audio and other
owned regions remain unchanged. Baselines execute the former per-line key
and single-row lookup against the same OAM and compare every staged byte.

| Profile, initial display | GCC 7 interval | GCC 7 per-line | GCC 16 interval | GCC 16 per-line |
| --- | ---: | ---: | ---: | ---: |
| Joe | 213,729 | 2,082,038 | 213,673 | 1,983,080 |
| Sandman | 244,458 | 2,367,304 | 243,914 | 2,273,884 |
| Macho Man | 244,827 | 2,328,446 | 244,107 | 2,232,522 |

The benchmark baseline excludes the new region validation, so this is a
conservative comparison. The observed component stack peaks are 140 / 134
bytes, including initialization and benchmark roots; they are not a nested
main-plus-IRQ bound. Minimum SPI read and payload-write leads are 17 clocks.

A logical 124,440-clock admission cutoff increments the epoch and overwrites
the 324-byte workspace while preparing Sandman. Both builds detect it, return
an invalid/unready token, and alter only 198 private staging bytes. Six corrupt
staging layouts are rejected before writes. This is not a real preempting
video ISR or a shared-SPI arbitration proof.

Sandman's foreground stage alone still takes about 244,000 clocks, beyond
the optimistic 124,440 clocks outside the current ISR. It excludes glyph and
actor composition, source-cache fills, raster command generation/publication,
gameplay and other field overhead. These results do not prove full speed.

Next work must reduce actual lookup/preparation cost and establish a complete
target link. Strict-key matching and coordination remain C. Consider fixed
vectors/perfect indexing and assembly matching, plus exact reuse. Also inspect
whether a cycle-exact full-22-byte masked raster could stream every current
TR47 span directly: moving the omitted Mac-gap clear into existing pixel
output slack might avoid expanded-source copying. That is an untested design
question; it requires the existing RGB/sync/audio/cycle proofs before adoption.
Preserve the full goal and the single padded dependency-embedded UZE requirement.

`probe_native_full_windows.py` establishes one prerequisite for that raster
experiment: all 38,563 current records can be reconstructed exactly by reading
a bank-contained 22-byte window at literal-address minus prefix, then masking
bytes outside the literal span. Blank rows use the existing zero source.
No pixel values, allocations or files are changed. This is a data proof only;
it neither implements the raster nor removes a cache or proves timing.
