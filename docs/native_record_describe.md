# Assembly source-record description (v60)

Native TR47 source description now runs in assembly for all14 current bout
images. It reads and validates the packed index, decodes the exact literal
window, and returns its physical span. The generic C reader remains the
reference and fallback for other layouts. No source graphics, SPI allocation,
production selection or shipping artifact changed.

## Implementation and selection

`NativeDirectRecordDescribe.s` provides the public
`PO_NativeDirectRecords_Describe` entry point for the native SPI backend.
It validates null pointers, the complete32-bit ID, row bounds and sticky
errors. It specializes only a single cached segment covering the complete
packet, with valid pool/bank/image bounds. Other shapes tail-call C without
modifying their arguments or state first.

The specialization computes `segment_base +12+3*ID`, captures the epoch,
reads exactly three index bytes with completed hardware SPI transfers, and
checks the epoch again. Interrupted reads retry at most nine times, matching
the C reader's outer3 x inner3 attempts for this layout. Corrupted bytes from
an interrupted attempt are discarded. Persistent interruption leaves the
output untouched and error3 recoverable; format errors are sticky.

A508-byte flash table contains all253 triangular literal windows plus the
blank code. The implementation rejects codes254/255, nonzero blank offsets,
out-of-pool offsets and literals extending beyond the packet. It commits the
six-byte output only after validation; blank is address0,prefix22,length0.
No literal payload is read or rewritten here.

The four saved registers hold state and output pointers; there is no local
buffer, heap or static SRAM. r1 and all callee-saved registers are preserved.
The fixed SPI reader preserves other port bits and closes CS after the last
completed receive. Minimum measured receive lead is17 clocks.

`NativeDirectRecordDescribeABI.c` asserts the16-byte state and six-byte span
layout. Compile only `PunchOutNativeDirectRecords.c` with
`-DPO_NativeDirectRecords_Describe=PO_NativeDirectRecords_DescribeReference`
and link the two new files. Other callers retain the public name, so both
the row-planning adapter and source-cache fills use assembly. The existing
row-coordinator per-file rename remains necessary as documented in v59.

This is explicitly a native hardware-SPI backend, using the actual volatile
`po_epoch`. Like the existing native provider, it has no hardware IO-failure
status signal. Sticky IO errors from other paths are still respected. It is
not a replacement for arbitrary software/SD physical providers. The generic
multi-segment fallback continues using the existing provider.

## Verification

`test_native_record_describe.py` passes with GCC7.3 and16.1 candidate ELFs.
Each compiler run checks:

- All38,053 real source IDs in14 bout images against the separately compiled
  C description. Full state, result and output bytes agree. Every returned
  span independently reconstructs the exact22-byte source record. No real
  current-layout query enters the C fallback, and none writes SPI RAM.
- All254 window codes in both SPI banks and at both legal packet ends:
  1,016 synthetic cases. The actual508 flash bytes are checked against the
  independently decoded window table at the relocated program address.
- 254 overlapping-segment cases, including a metadata entry straddling the
  first22-byte segment, plus four altered cached-state shapes. All258
  fallback cases exactly match the generic C reader.
- 19 malformed/API cases: illegal codes, offsets and lengths, wide IDs,
  null arguments, sticky errors, interrupted-error recovery and empty rows.
  Failure leaves the output untouched.
- One-shot and permanent epoch changes with/without corrupted receive bytes.
  One-shot data is discarded and retried; permanent interruption performs
  nine index attempts/27 receives and fails atomically, exactly like C.
- Physical stack, guards, C ABI, completed SPI transfers, no SPI writes and
  minimum17-clock receive lead. The unit harness includes C/init/fallback
  paths; its maximum observed stack is110/101 bytes.

For Sandman's3,223 source IDs, assembly takes1,189,279 clocks on either
compiler (361–369 per call). C takes2,542,556 clocks on GCC7.3 and2,358,026
on GCC16.1: approximately2.1x/2.0x the native assembly cost.

`test_native_record_describe_video.py` also rebuilds and executes the real
consumer chain on both compilers: descriptor, row coordinator, emitter,
source cache, atomic publisher, hybrid ISR, mixer, HSYNC and selected nonblank
font entries. It retains all14-profile/3,584-case coordinator differentials,
eight logical IO-event interruption cases and publisher rejection checks.

Five consecutive192-line fields still match every RGB value/timestamp,
sync edge and audio value/timestamp, with352,833 clocks per ISR. Cases include
90 masked rows,25 replacement IDs, wide KO, PCM expiry/wrap, complete hidden
seed, terminal actor handoff and scratch-workspace reload after scanout.
No current scanout field executes the C description fallback.

The fixtures use original Sandman base-pose strips and selected native font
entries, with synthetic upper/crowd data. The driver supplies semantic inputs
and the independent nine-byte reference, not candidate command construction.
This is not an executed-original-ROM whole-fight pixel or field469 proof.

## Preparation measurements

These counts include real planning/packing/source fills/tag commit/publication
but exclude glyph/OAM/NR52 frontend work, core gameplay and outer IRQ cost.

| Sandman fixture | GCC7.3 | GCC16.1 |
|---|---:|---:|
| Cold pose0 |584,494|542,654|
| Repeated pose0 |125,932|125,953|
| Pose26,25 new source IDs |330,382|313,460|
| Same wide KO pose26, PCM |210,195|202,477|
| Same wide KO pose26 |210,194|202,478|

The changed-pose costs were389,112/365,003 in v59, so this step saves
58,730/51,543 clocks, about15%/14%. Observed preparation stack falls from
172/161 to132/112 bytes. Warm behavior barely changes because retained
sources do not require descriptions.

The isolated preparation/reference text is12,002/10,872 bytes, including the
508-byte table, generic fallback and reference roots, with zero data/BSS.
This is not a full-target flash delta. The images remain14 x131,072 bytes,
with minimum1,308 bytes free; no content was removed to obtain the speedup.

Repeated-pose preparation still exceeds the optimistic124,440-clock window
before excluded work. Cold and changed fields remain much slower. Logical
expiry tests refuse publication after84/87 collected rows; they verify
detection rather than actual IRQ/SPI admission safety.

## Remaining work

Classification, the metadata adapter, cold cache fill, tag reconstruction/
commit and the glyph/NR52 frontend remain critical C work to convert or
eliminate through exact incremental processing. Full current flash/SRAM/stack
and interrupt/SPI ownership still need verification. Original-ROM movement
must run through the real native frontend with field469 HUD/crowd/gameplay,
round returns and complete normal/SLOW bouts before release.

The objective still requires all performance-critical elements in assembly;
full-game assembly is authorized if necessary. No new UZE is shipped here.
Final distribution remains one padded `PUNCHOUT.UZE` using packrom
`dependency=` embedded assets, with no EEPROM or runtime sidecars. Run
`python3 tools/verify_native_v60.py` for the source-bound checkpoint.
