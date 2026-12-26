# Native command preparation and assembly paths (v58)

The allocated128 KiB sources now have a real AVR command builder and atomic
publisher, with assembly hot paths for command emission and retained-source
lookup. This remains a component checkpoint: production is unchanged, and
the native frontend does not yet meet the preparation deadline.

The active objective includes the user's new requirement that performance
critical elements use assembly; the entire game may move to assembly if
profiling requires it. Portable C implementations remain verification
references. Remaining critical C paths have not been declared complete.

## Builder and ownership

`PunchOutNativeDirectCommands_Row` converts NR52 IDs and calibrated drawing
PCs into semantic rows, retaining original wrap-before-scroll coordinates.
Fallback opponent inputs are typed IDs and canvas coordinates, not legacy
physical OP records. It rejects unrepresentable IDs, positions, flags and PCs
without changing output. Actual NR52/font relocation and original sprite-zero
viewport selection remain upstream frontend work.

The builder owns50 caller-state bytes and a caller-provided10..250-byte batch,
in multiples of10. The tested scanout batch is120 bytes. It uses the existing
source-cache workspace448 bytes and the unchanged SC57 SPI allocations; no
new SPI region or static SRAM is allocated. Cache20 + reader16 + builder50 +
batch120 =206 caller bytes, excluding workspace, input/output, glyph state and
stack. Whole-target SRAM ownership and fit are still unproven.

Init reads the two SC57 command addresses and validates PN52's canonical
blank ID from header+24. ID0 is not generally blank. It rejects command/cache
overlaps and workspace/state/batch aliases. Begin chooses buffer0/1, validates
the erase policy and starts source pinning. Exactly144 Push calls supply
natural rowsY80..223.

Retained sources use complete22-byte reads, avoiding repeated descriptions.
On a cache miss the builder describes/classifies the exact TR47 literal.
Immutable RAW/MASKED and shared ZERO sources are resolved immediately.
Expanded sources are recorded in an18-byte pending bitmap and patched only
after every future retained source has been pinned. Pending OP words contain
IDs temporarily; their final trim is already21. Unfinished buffers must never
be published. Finish reads/patches only each pending three-byte OP word,
instead of reading and rewriting ten bytes.

Actor prefetch is generated in C/assembly, not by the test driver:
`OP(y),actors(y-1),trim(y)`. TheY80 complete-source seed goes in slot151.
Finish adds eight terminal rows, with the actual terminal blank font, then
resolves misses, commits cache tags, and returns field metadata. The initial
trim belongs toOP81, not the hidden seed. Finish failure leaves the returned
field unchanged and prevents publication.

`PlayableNativeDirectCommands_Publish` saves SREG, disables interrupts, checks
builder/cache phase, error, open window and both epochs, publishes the16-bit
front together with initial trim and erase gap, closes admission, and restores
SREG. It rejects repeated, closed-window and stale-epoch publication. This
atomic commit does not itself establish safe preparation admission. Deadline
expiry can leave cache or commands mutated; keeping the old front alone is
not a complete recovery strategy.

## Assembly implementations

`NativeDirectCommandEmit.s` packs one exact ten-byte record with no local
frame, using only caller-saved registers. It preserves r1 and the C ABI.
Full batches tail-call a checked C flush; per-row packing is assembly. The
portable host emitter independently exercises the same protocol.

`NativeSourceProbe.s` replaces the builder's retained-source probe on AVR.
It checks the complete32-bit ID before narrowing, valid phase, sticky error,
admission and epoch; follows the16-bucket bounded hash; pins a hit; computes
the complete32-bit physical source using slot*22; and performs a final
admission check before changing output. Miss/error leaves output unchanged;
pin-only and null-state behavior match C. Malformed links/cycles are bounded.
It uses actual volatile frontend flags, no SPI and no new SRAM. C static
assertions verify both assembly state layouts. The existing C probe remains
the differential reference and is still used by other unconverted paths.

The raster and payload writer were already assembly. The row coordinator,
literal description, cold fill and metadata/glyph pipeline remain measured
critical work to migrate/optimize; this checkpoint does not satisfy the whole
assembly requirement yet.

## Verification

`test_native_direct_commands.py` checks the portable C reference:

- All38,053 allocated source IDs across14 bouts,272 complete preparations,
  batch capacities10/20/120/250, both buffers, varying erase policies, random
  legal positions and drawing PCs. It checks complete sources, masked windows,
  all actor prefetch bytes, hidden seed and terminal rows after all evictions.
- Retained sources requested last after replacement candidates.
- 1,725 interrupted-transfer faults/recoveries at every partial-byte boundary
  of representative command, pixel, tag, dirty and source transfers, using IO
  failure, epoch change and window closure.31 malformed API rejections.
- 20,000 deterministic independent coordinate/flag/ID cases,402 accepted,
  with unchanged output on failure. These are constructor fuzz, not a new
  executed-original-ROM movement proof; the latter remains in the v57 chain.

`test_native_direct_command_video.py` passes with GCC7.3 and16.1, LTO. Each
compiler runs the real builder, real SPI providers, atomic publisher, actual
hybrid ISR, mixer, HSYNC, terminal blank and selected nonblank native font
entries. The driver supplies semantic fixtures and builds the independent
nine-byte reference only; it never builds or publishes candidate commands.

Five consecutive192-line fields match every RGB value/timestamp, sync edge,
audio value/timestamp, and352,833-clock ISR total. Cases include normal and
wide erase, KO, PCM expiry/wrap,90 actual masked rows, source replacement,
nonblank actors, and workspace reload after scanout. The upper/crowd fixtures
remain synthetic; no claim of original-ROM whole-fight pixels is made.

Each compiler additionally executes:

- All325 emitter positions over every supported batch capacity10..250.
- All38,053 assembly source lookups, every bout, randomized physical slots
  and pin bits, with exact addresses/pins and no SPI IO.
- 18 assembly/C probe differential cases: misses, pin-only/null, malformed
  head/cycle, phases, wide IDs, sticky errors and admission/epoch faults.
- 15 failed publication attempts.17 observed metadata/window stores occur
  only with interrupts disabled; the saved I flag is restored.
- A124,440-clock admission-expiry hook: publication is refused after61/69
  collected rows. This is detection-only, not real IRQ/SPI preemption proof.

## Actual preparation cost

The old v57 driver handled source planning and packing on the host. Its137,023
changed-pose result is not a full preparation measurement. The new test
includes actual AVR description, planning, command construction, unresolved
patching, tag commit and publication. It still excludes the glyph/OAM/NR52
frontend, original core update and outer IRQ cost.

| Sandman fixture | GCC7.3 | GCC16.1 |
|---|---:|---:|
| Cold pose0 |700,358|632,558|
| Repeated pose0 |152,142|134,262|
| Pose26,25 new sources |405,380|367,352|
| Repeated wide KO pose26, PCM |265,543|238,336|
| Repeated wide KO pose26 |265,542|238,337|

The initial C implementation measured765,453/692,004 cold and203,922/184,395
for the repeated pose. Canonical-zero recognition, minimal OP patching, C
frame isolation and the two assembly paths reduce the repeated-pose cost
about25%/27%. The repeated masked pose remains expensive because immutable
masked sources are described again. Per-function/per-API profiles are saved
in each report and identify the next paths to convert or reuse incrementally.

Preparation harness text is10,254/9,144 bytes, data/BSS zero; maximum observed
component stack172/161 bytes. This includes the retained C probe/converter
test roots and is not a full-target flash delta. Components are deliberately
relocated at0x8000 above the ISR in an isolated ELF, not a final game layout.

All these costs remain over the optimistic124,440-clock allowance before
gameplay/frontend costs. Native full-speed pacing, field469, exact original
Mac animation through the real frontend, round returns, and whole-bout proof
remain required. Full current flash/SRAM/stack fit remains unverified.

No new release is produced. Distribution must remain one padded
`PUNCHOUT.UZE` using packrom `dependency=` embedded assets, no EEPROM or
runtime sidecars. Run `python3 tools/verify_native_v58.py` for the checkpoint.
