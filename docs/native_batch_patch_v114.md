# Batched partial commands and foreground ASM, v114

The original goal remains active and incomplete. This component preserves
the PN54 graphics and command semantics while reducing changed-field work.
Production PO_NATIVE_VIDEO is still 0; no new playable UZE is published.

NativeForegroundRowsPatch.s replaces the private C foreground coordinator.
It validates the same inputs, copies the source into an eight-byte local
frame, groups dirty rows at foreground-event boundaries, performs the real
key/vector lookups and writes only masked SRAM triples. The foreground frame
stays invalid as a whole; mapper bytes348..447 and all unmasked rows survive.
The eight mask constants live in flash. There is no new static SRAM.

NativeImmutableBatchPatchRow.s packs adjacent changed rows into the existing
90-byte command batch. Two previously reserved command-state bytes record
pending actors and their row index. At a dirty run's start it writes the
first opcode into the preceding temporal record (seed151 for row0). Each
subsequent dirty row completes the preceding record using its opcode and
the pending actors. The run ends with a batch flush and its last actors.
Complete records rewrite their existing trim21. Terminal blanks and clean
source/actor bytes remain unchanged. A run of n rows writes10*n-1 command
bytes, versus9*n previously, but greatly reduces SPI transaction setup.
Several runs write10*n-runs bytes. All writes still target only the back
commands and the admitted field-cache slot; source pixels are immutable.

The row coordinator is assembly; the shared window/write/failure helpers are
still C, as are the field runner, snapshot protocol and grouped metadata
parser. This does not satisfy the all-critical-ASM requirement yet. The C
row specification remains in NativeImmutableBatchPatch.c.

The broad experiment allowed all144 dirty rows through this path. It proved
correct, but dense Sandman updates regressed. The selected adaptive build
batches up to127 dirty rows, uses the full producer for denser fields and
detects an already-dense mask before doing a redundant mapper Begin. The
127 cutoff is a measured heuristic for this corpus, not a general deadline
bound. Namespace changes still require a full rebuild. No game update is
skipped and no input is changed by the optimization.

Direct AVR C/ASM comparisons run on both compilers:

* Foreground:350 cases on all14 layouts, including full, empty, one-row,
  gapped and128 deterministic random masks, malformed inputs and interrupted
  physical reads. All masked rows, event bytes, error states and SPI reads
  agree; mapper/input bytes stay unchanged.
* Batch emission:251 cases on all14 layouts and both command buffers,
  including144-row runs, gaps, row0/143,128 deterministic random masks,
  capacities10..90, rejection cases and18 interrupted bursts. A separate
  byte oracle checks complete command images. C/ASM traces and states agree.

The test C references are compiled as external non-LTO translation units.
Calling a private C function extracted from a whole-program link with null
arguments is insufficient: LTO can specialize its guards to its only caller.
The standalone references retain the literal C rejection contract.

The live suites compare Joe, Sandman and the match13 referee/overlap fixtures
against the full producer. GCC7 tests5 base fields; GCC16 tests20, including
both command buffers and erase widths. Only tired setting0 is in these live
suites. All foreground/semantic/command bytes match the verified C fixtures;
additional captured transitions compare the changed producer against actual
full preparations. Cache read/write interruptions, late-ready recovery and
the original full-producer fault suite remain checked. Alternation tests
perform real publications through both cache slots and reject five aliases
before SPI. Separate publisher tests execute174 cases per compiler, including
both incoming IRQ states and CLI-protected metadata stores. These are not
physical preempting-raster tests or a whole-bout run.

The adaptive component uses62,198 flash bytes with GCC7 and61,540 with GCC16.
All eight calibrated graphics sections remain byte/address exact. Static
data remains58 bytes; no SPI allocation or state-size increase occurs.
The existing1664-byte IF01 cache, all14 images131072 bytes and minimum2617
free bytes remain unchanged. The broader overlap tests measure432/460 bytes
of component stack. Complete application/audio/IRQ flash and SRAM fit is
still unproved.

Only exact-input hits meet the optimistic124439.67-clock preparation window.
The moderate changed paths improve, while dense cases remain several times
over budget. The checkpoint report records matched before/after measurements
and retains the broad experiment's regressions; it must not be presented as
full-speed gameplay or uniform acceleration of every possible frame.

Selected GCC16 ranges: identical inputs41,546–41,554 clocks; Sandman32-row
updates205,942–209,398; Joe80-row update464,131–464,689; tested dense updates
564,315–581,836. These are component preparations, excluding a complete
application/game-update/audio/raster workload.

Fresh original-ROM execution is limited to16,640 input-history and human
fight-selection comparisons (tools/test_mac_input_rom.py). Stable controller
samples are covered; action streams and attract mode are excluded. This is
a host C leaf comparison, not a complete AVR gameplay replay. No physical
field469 handoff, new raster replay, live HUD/crowd or whole-bout pacing is
verified here. Perfect1:1 Mac mechanics
and the entire playable128K game remain unproved. The existing release stays
unchanged; final delivery still requires a single padded PUNCHOUT.UZE using
packrom dependency=, with embedded assets and no EEPROM/runtime sidecars.
